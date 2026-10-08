"""Talks to the AI models running on THIS computer, through Ollama. The only file that does.

WHAT'S IN IT
    chat(messages)     sends a conversation to the language model (client.toml [ai] model) and
                       returns its reply as text, with how long it took
    embed(texts)       turns texts into embeddings (lists of 768 numbers) with the embedding model,
                       for the lookup in retrieve.py
    is_running()       is Ollama up, and are the models downloaded?

PRIVACY
    Ollama runs on this machine at http://localhost:11434. This file refuses any other address,
    so a settings mistake can't send the client's data to another computer.

SPEED (measured on the development laptop: a low-power Intel i7, no graphics card)
    Ollama remembers the start of the last prompt. If the next prompt starts with exactly the same
    words, it skips re-reading them: a 1,200-word prompt took 49 seconds the first time and 1 second
    the second. So prompts.py always starts with the same fixed instructions, and only the small
    question-specific part comes at the end. keep_alive keeps the model loaded between questions
    (loading it takes about 30 seconds).
"""

import time
from dataclasses import dataclass
from urllib.parse import urlparse

import ollama

from helpers import client

LOCAL_ADDRESSES = {"localhost", "127.0.0.1", "::1"}
if urlparse(client.AI_OLLAMA_URL).hostname not in LOCAL_ADDRESSES:
    raise RuntimeError("client.toml [ai] ollama_url must be on this computer (localhost): "
                       "Ask Kovela never sends data to another machine.")

# If the model sends nothing for this long, give up rather than leave the page hanging. (Measured:
# when the laptop ran out of memory, one call stalled for 52 minutes.) agent.py turns the error into
# "the AI didn't answer in time". It can't be much shorter: the first question after the model has
# been unloaded must load it and read the fixed instructions, which took 3-4 minutes on the laptop.
CALL_TIME_LIMIT_SECONDS = 600
_ollama = ollama.Client(host=client.AI_OLLAMA_URL, timeout=CALL_TIME_LIMIT_SECONDS)
KEEP_LOADED = "30m"        # keep the model in memory for 30 minutes after the last question
_can_think = {}            # model name -> does it have a "thinking" mode to switch off?


@dataclass
class Reply:
    text: str                 # what the model wrote
    seconds: float            # how long it took, in total
    prompt_tokens: int = 0    # how much it read (tokens are word pieces)
    output_tokens: int = 0    # how much it wrote


def _thinks(model):
    """Some models can 'think out loud' before answering, which is slow on a laptop. We switch it
    off, but only for models that have the option (asking others to switch it off is an error)."""
    if model not in _can_think:
        _can_think[model] = "thinking" in (_ollama.show(model).capabilities or [])
    return _can_think[model]


def chat(messages, model=None, max_tokens=400, on_text=None):
    """Send a conversation and return the model's reply.

    messages: a list like [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]
    max_tokens: the longest reply allowed, so a confused model can't write forever.
    on_text: optional function given each new piece of the reply as it's written ("streaming"), so
             the page can show the words as they come instead of waiting for the whole answer.
    """
    model = model or client.AI_MODEL
    options = {
        "temperature": 0,             # always the most likely words: the same question gives the same SQL
        "num_ctx": client.AI_CONTEXT, # how much text it can hold at once
        "num_predict": max_tokens,
    }
    extra = {"think": False} if _thinks(model) else {}
    started = time.perf_counter()
    if on_text:
        pieces, response = [], None
        for response in _ollama.chat(model=model, messages=messages, options=options,
                                     keep_alive=KEEP_LOADED, stream=True, **extra):
            piece = response.message.content or ""
            pieces.append(piece)
            on_text(piece)
        text = "".join(pieces)          # the last piece also carries the counts used below
    else:
        response = _ollama.chat(model=model, messages=messages, options=options, keep_alive=KEEP_LOADED, **extra)
        text = response.message.content or ""
    if "</think>" in text:            # a model that thought anyway: keep only the part after its thinking
        text = text.split("</think>")[-1]
    return Reply(text=text.strip(), seconds=round(time.perf_counter() - started, 2),
                 prompt_tokens=response.prompt_eval_count or 0, output_tokens=response.eval_count or 0)


def embed(texts, kind="document"):
    """Embeddings for a list of texts. nomic-embed-text works best when told whether a text is a
    question being looked up ("query") or a piece of knowledge being stored ("document")."""
    prefix = "search_query: " if kind == "query" else "search_document: "
    response = _ollama.embed(model=client.AI_EMBED_MODEL, input=[prefix + t for t in texts], keep_alive=KEEP_LOADED)
    return response.embeddings


def is_running():
    """(True, "") if Ollama is up with both models downloaded, else (False, what's wrong)."""
    try:
        installed = {m.model for m in _ollama.list().models}
    except Exception:
        return False, "Ollama isn't running. Start the Ollama app, then try again."
    for name in (client.AI_MODEL, client.AI_EMBED_MODEL):
        if name not in installed and f"{name}:latest" not in installed:
            return False, f"The model {name} isn't downloaded. Run: ollama pull {name}"
    return True, ""
