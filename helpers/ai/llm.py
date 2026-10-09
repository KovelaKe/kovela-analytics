"""Talks to the AI models. The only file that does.

THE TWO MODES (client.toml [ai], and helpers/ai/modes.py for the rules)
    private   Ollama, on THIS computer. This file refuses any Ollama address that isn't this
              machine, so a settings mistake can't send the client's data to another computer.
    fast      Groq, a cloud service with an OpenAI-style web API, running a much bigger model.
              Before anything is sent, modes.fast_ready() must say yes: only the fictional demo
              data, and only with a key. A real client's data never goes there.

WHAT'S IN IT
    chat(messages, mode=...)   sends a conversation to the model and returns its reply as text,
                               with how long it took
    embed(texts)               turns texts into embeddings (lists of 768 numbers), for the lookup
                               in retrieve.py
    embedder()                 which embedding model is in use here: Ollama's when it's running,
                               otherwise FastEmbed's copy of the same model (the demo website,
                               which has no Ollama)
    is_running()               is Ollama up, and are the models downloaded? (private mode)
    Busy                       the error when Groq says "too many requests" (its free limit)

SPEED (private mode; measured on the development laptop: a low-power Intel i7, no graphics card)
    Ollama remembers the start of the last prompt. If the next prompt starts with exactly the same
    words, it skips re-reading them: a 1,200-word prompt took 49 seconds the first time and 1 second
    the second. So prompts.py always starts with the same fixed instructions, and only the small
    question-specific part comes at the end. keep_alive keeps the model loaded between questions
    (loading it takes about 30 seconds).
"""

import json
import time
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx
import ollama

from helpers import client, keys

LOCAL_ADDRESSES = {"localhost", "127.0.0.1", "::1"}
if urlparse(client.AI_OLLAMA_URL).hostname not in LOCAL_ADDRESSES:
    raise RuntimeError("client.toml [ai] ollama_url must be on this computer (localhost): "
                       "private mode never sends data to another machine.")

# If the model sends nothing for this long, give up rather than leave the page hanging. (Measured:
# when the laptop ran out of memory, one call stalled for 52 minutes.) agent.py turns the error into
# "the AI didn't answer in time". It can't be much shorter: the first question after the model has
# been unloaded must load it and read the fixed instructions, which took 3-4 minutes on the laptop.
CALL_TIME_LIMIT_SECONDS = 600
FAST_TIME_LIMIT_SECONDS = 60   # Groq answers in seconds; a whole minute means something's wrong
# How each model family is told to think little, or not at all, before answering (the API's
# reasoning_effort). Qwen3 can switch thinking off; GPT-OSS always thinks a little, so "low".
THINKING = {"qwen3": "none", "gpt-oss": "low"}
# GPT-OSS's short thinking may count toward the reply's length limit, so it gets this much extra
# room. Otherwise a short explanation (150 tokens) could be used up by thinking and come back empty.
THINKING_ROOM = 1000
_ollama = ollama.Client(host=client.AI_OLLAMA_URL, timeout=CALL_TIME_LIMIT_SECONDS)
KEEP_LOADED = "30m"        # keep the model in memory for 30 minutes after the last question
_can_think = {}            # model name -> does it have a "thinking" mode to switch off?


class Busy(RuntimeError):
    """Groq said "too many requests": the free plan's limit (per minute or per day) is used up."""


@dataclass
class Reply:
    text: str                 # what the model wrote
    seconds: float            # how long it took, in total
    prompt_tokens: int = 0    # how much it read (tokens are word pieces)
    output_tokens: int = 0    # how much it wrote


def chat(messages, model=None, max_tokens=400, on_text=None, mode="private"):
    """Send a conversation and return the model's reply.

    messages: a list like [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]
    max_tokens: the longest reply allowed, so a confused model can't write forever.
    on_text: optional function given each new piece of the reply as it's written ("streaming"), so
             the page can show the words as they come instead of waiting for the whole answer.
    mode: "private" (Ollama, on this computer) or "fast" (Groq; the demo data only).
    """
    if mode == "fast":
        from helpers.ai import modes          # imported here because modes.py itself uses this file
        ready, why_not = modes.fast_ready()
        if not ready:                          # THE LOCK: nothing has been sent, and nothing will be
            raise PermissionError(why_not)
        return fast_chat(messages, model or client.AI_FAST_MODEL, max_tokens, on_text,
                         url=client.AI_FAST_URL, key=keys.groq_key())
    return _private_chat(messages, model or client.AI_MODEL, max_tokens, on_text)


# ---------------------------------------------------------------------------------------
# Private mode: Ollama on this computer
# ---------------------------------------------------------------------------------------

def _thinks(model):
    """Some models can 'think out loud' before answering, which is slow on a laptop. We switch it
    off, but only for models that have the option (asking others to switch it off is an error)."""
    if model not in _can_think:
        _can_think[model] = "thinking" in (_ollama.show(model).capabilities or [])
    return _can_think[model]


def _private_chat(messages, model, max_tokens, on_text):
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
    return Reply(text=_without_thinking(text), seconds=round(time.perf_counter() - started, 2),
                 prompt_tokens=response.prompt_eval_count or 0, output_tokens=response.eval_count or 0)


def _without_thinking(text):
    """A model that 'thought' anyway (<think> ... </think>): keep only the part after its thinking."""
    if "</think>" in text:
        text = text.split("</think>")[-1]
    return text.strip()


# ---------------------------------------------------------------------------------------
# Fast mode: an OpenAI-style web API (Groq)
# ---------------------------------------------------------------------------------------

class _NoSuchOption(Exception):
    """The server didn't accept the "don't think" option (only some models have it)."""


def fast_chat(messages, model, max_tokens, on_text=None, *, url, key, transport=None):
    """Fast mode: the same conversation, sent over the internet to an OpenAI-style API (Groq).

    chat() calls this only after the lock has said yes. The address and key are passed in, not
    read here, so the tests can point it at a fake server, or at Ollama's own OpenAI-style API,
    without a real key. (transport is for those tests too.)
    """
    payload = {"model": model, "messages": messages, "temperature": 0,   # the same question gives the same SQL
               "max_tokens": max_tokens, "stream": bool(on_text)}
    # Models that think out loud before answering are told to keep it short: thinking is slow and
    # uses up the free plan's tokens. (Groq returns GPT-OSS's thinking separately, never in the answer.)
    family = next((name for name in THINKING if name in model.lower()), None)
    if family:
        payload["reasoning_effort"] = THINKING[family]
    if family == "gpt-oss":
        payload["max_tokens"] = max_tokens + THINKING_ROOM
    started = time.perf_counter()
    with httpx.Client(base_url=url, headers={"Authorization": f"Bearer {key}"},
                      timeout=FAST_TIME_LIMIT_SECONDS, transport=transport) as http:
        try:
            text, usage = _fast_send(http, payload, on_text)
        except _NoSuchOption:                  # this model doesn't have the switch: ask again without it
            payload.pop("reasoning_effort", None)
            text, usage = _fast_send(http, payload, on_text)
    return Reply(text=_without_thinking(text), seconds=round(time.perf_counter() - started, 2),
                 prompt_tokens=usage.get("prompt_tokens") or 0, output_tokens=usage.get("completion_tokens") or 0)


def _fast_send(http, payload, on_text):
    """Send the request once. Returns (the reply's text, the token counts)."""
    if not payload["stream"]:
        response = http.post("/chat/completions", json=payload)
        _stop_if_refused(response, payload)
        body = response.json()
        return body["choices"][0]["message"].get("content") or "", body.get("usage") or {}

    # Streaming: the reply arrives as "server-sent events", one line per piece: data: {...}
    pieces, usage, passer = [], {}, _ThinkingFilter(on_text)
    with http.stream("POST", "/chat/completions", json=payload) as response:
        if response.status_code >= 400:
            response.read()                    # the error message, before deciding what to say
            _stop_if_refused(response, payload)
        for line in response.iter_lines():
            if not line.startswith("data:"):
                continue
            data = line[len("data:"):].strip()
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            # The token counts come with the last piece (Groq puts them under "x_groq")
            usage = chunk.get("usage") or (chunk.get("x_groq") or {}).get("usage") or usage
            for choice in chunk.get("choices") or []:
                piece = (choice.get("delta") or {}).get("content") or ""
                if piece:
                    pieces.append(piece)
                    passer.feed(piece)
    return "".join(pieces), usage


def _stop_if_refused(response, payload):
    """Turn an error from the API into a plain message (or a retry without the "don't think" option)."""
    status = response.status_code
    if status < 400:
        return
    try:
        detail = response.json()["error"]["message"]
    except Exception:
        detail = response.text
    if status == 429:
        raise Busy("The fast model's free limit is used up for now (Groq said: too many requests).")
    if status in (401, 403):
        raise PermissionError("Groq refused the key. Check [groq] api_key in the private settings.")
    # A model without the "don't think" option: servers word it differently ("reasoning_effort is
    # not supported", "model does not support thinking"), so look for either word
    if status == 400 and "reasoning_effort" in payload and ("reason" in detail.lower() or "think" in detail.lower()):
        raise _NoSuchOption()
    raise RuntimeError(f"The fast model's service said {status}: {detail[:200]}")


class _ThinkingFilter:
    """Passes the reply's pieces on to the page as they arrive, except a "thinking" block at the
    very start (<think> ... </think>), which some models write even when asked not to."""

    def __init__(self, on_text):
        self.on_text, self.seen, self.passing = on_text, "", False

    def feed(self, piece):
        if not self.on_text:
            return
        if self.passing:                       # past any thinking: pass every piece straight on
            self.on_text(piece)
            return
        self.seen += piece
        start = self.seen.lstrip()
        if len(start) < len("<think>") and "<think>".startswith(start):
            return                             # might still turn into "<think>": wait for more
        if not start.startswith("<think>"):
            self.passing = True                # no thinking block: show everything so far
            self.on_text(self.seen)
        elif "</think>" in self.seen:
            self.passing = True                # thinking finished: show only what comes after it
            after = self.seen.split("</think>", 1)[1].lstrip()
            if after:
                self.on_text(after)


# ---------------------------------------------------------------------------------------
# Embeddings for the lookup (retrieve.py)
# ---------------------------------------------------------------------------------------

_fastembed = {}                         # FastEmbed's model, loaded once (it takes a few seconds)
_ollama_seen = {"at": -1e9, "ok": False}


def _ollama_has_embedder():
    """Is Ollama here, with the embedding model? Asked on every question, so checked at most once a minute."""
    now = time.monotonic()
    if now - _ollama_seen["at"] > 60:
        try:
            installed = {m.model for m in _ollama.list().models}
            name = client.AI_EMBED_MODEL
            _ollama_seen["ok"] = name in installed or f"{name}:latest" in installed
        except Exception:                      # Ollama isn't running, or isn't installed (the demo website)
            _ollama_seen["ok"] = False
        _ollama_seen["at"] = now
    return _ollama_seen["ok"]


def embedder():
    """"ollama" when Ollama is here (a computer with it installed), else "fastembed" (the demo
    website). Both run the same nomic model, but their numbers differ very slightly (measured:
    0.97 similarity for the same text), so each has its own index file (retrieve.index_path())."""
    return "ollama" if _ollama_has_embedder() else "fastembed"


def embed(texts, kind="document"):
    """Embeddings for a list of texts. nomic-embed-text works best when told whether a text is a
    question being looked up ("query") or a piece of knowledge being stored ("document")."""
    prefix = "search_query: " if kind == "query" else "search_document: "
    texts = [prefix + t for t in texts]
    if embedder() == "ollama":
        return _ollama.embed(model=client.AI_EMBED_MODEL, input=texts, keep_alive=KEEP_LOADED).embeddings
    if "model" not in _fastembed:
        from fastembed import TextEmbedding    # only needed where there's no Ollama
        _fastembed["model"] = TextEmbedding(client.AI_FAST_EMBED_MODEL)
    return [vector.tolist() for vector in _fastembed["model"].embed(texts)]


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
