"""Tests for Ask Kovela's two modes (Fast / Private), the lock, and the cloud connection.

    python tests/test_ai_modes.py                # no AI model needed (about 20 seconds)
    python tests/test_ai_modes.py --with-model   # also section 6: real calls (a few minutes)

No real Groq key is used. Section 2 talks to a FAKE server that replies the way Groq does
(httpx's MockTransport), and section 6 uses Ollama's own OpenAI-style API on this computer as a
stand-in for Groq: the same kind of web API, so the same code is exercised end to end.

What's tested:
    1. The lock (helpers/ai/modes.py): fast mode is allowed on the demo data with a key, and refused
       if ANY of the three conditions fails. A refused fast call sends NOTHING.
    2. The cloud connection (llm.fast_chat) against a fake server: a normal reply, a streamed reply,
       a "thinking" block removed, "too many requests" (Busy), a refused key, a model without the
       "don't think" option (it retries without it), and a server error.
    3. The agent turns those problems into plain answers, never a crash.
    4. The settings reader (helpers/keys.py): Neon's sslmode is passed on; the public-demo flag.
    5. The lookup: Ollama and FastEmbed each have their own index file; FastEmbed gives 768 numbers.
    6. (--with-model) fast_chat against Ollama's real OpenAI-style API, plain and streamed; then a
       whole question answered by the agent in fast mode (the lock told a test key exists).

Each check prints "ok" or "FAIL"; the script exits with an error code if anything failed.
"""

import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))      # so "helpers" can be imported when run from anywhere

from helpers import client, keys                       # noqa: E402
from helpers.ai import agent, llm, modes, retrieve     # noqa: E402

failures = 0
ALL = ["BR001", "BR002", "BR003", "BR004", "BR005"]
real = {"groq_key": keys.groq_key, "settings": keys.settings, "fast_chat": llm.fast_chat, "demo": client.DEMO,
        "fingerprint": modes._fingerprint, "has_embedder": llm._ollama_has_embedder,
        "url": client.AI_FAST_URL, "model": client.AI_FAST_MODEL}


def check(name, passed, detail=""):
    """Print one result line and count failures."""
    global failures
    failures += not passed
    print(f"[{' ok ' if passed else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))


def restore():
    """Put back everything a test pretended."""
    keys.groq_key, keys.settings, llm.fast_chat = real["groq_key"], real["settings"], real["fast_chat"]
    client.DEMO, modes._fingerprint, llm._ollama_has_embedder = real["demo"], real["fingerprint"], real["has_embedder"]
    client.AI_FAST_URL, client.AI_FAST_MODEL = real["url"], real["model"]
    modes._demo_checked.clear()


def raises(error_type, action):
    """Does action() raise this kind of error? Returns (True/False, the message)."""
    try:
        action()
        return False, "no error"
    except error_type as problem:
        return True, str(problem)
    except Exception as problem:                 # the wrong kind of error
        return False, f"{type(problem).__name__}: {problem}"


# ---------------------------------------------------------------------------------------
print("\n1. The lock: fast mode only on the demo data, only with a key")
restore()
check("the database is recognised as the demo data", modes.is_demo_data())
keys.groq_key = lambda: ""
ok, why = modes.fast_ready()
check("no Groq key -> fast mode refused", not ok, why)
keys.groq_key = lambda: "gsk_test_key"
ok, why = modes.fast_ready()
check("demo data + key -> fast mode allowed", ok)
client.DEMO = False
ok, why = modes.fast_ready()
check("client.toml demo = false -> refused, even with a key", not ok, why)
client.DEMO = real["demo"]
modes._demo_checked.clear()
modes._fingerprint = lambda: (["Real Pharmacy Thika"], 51234, 160022)     # a real client's data
ok, why = modes.fast_ready()
check("a database that isn't the demo -> refused, even with demo = true and a key", not ok, why)
modes._fingerprint = lambda: None                                        # the database can't be reached
modes._demo_checked.clear()
check("a database that can't be checked -> refused", not modes.fast_ready()[0])
modes._fingerprint, sent = real["fingerprint"], []
modes._demo_checked.clear()
llm.fast_chat = lambda *a, **k: sent.append((a, k))                      # record instead of sending
keys.groq_key = lambda: ""
refused, message = raises(PermissionError, lambda: llm.chat([{"role": "user", "content": "hi"}], mode="fast"))
check("a refused fast call raises PermissionError and sends NOTHING", refused and not sent, message)
keys.groq_key = lambda: "gsk_test_key"
llm.chat([{"role": "user", "content": "hi"}], mode="fast")
check("an allowed fast call goes to client.toml's https address with the key",
      len(sent) == 1 and sent[0][1].get("url") == client.AI_FAST_URL and sent[0][1].get("key") == "gsk_test_key"
      and sent[0][1]["url"].startswith("https://"), sent[0][1].get("url") if sent else "")
restore()


# ---------------------------------------------------------------------------------------
print("\n2. The cloud connection, against a fake server that replies like Groq")
seen = []


def fake_server(behaviour):
    """A fake OpenAI-style server. behaviour(request_json, call_number) -> httpx.Response."""
    def handle(request):
        body = json.loads(request.content)
        seen.append({"body": body, "auth": request.headers.get("authorization"), "path": request.url.path})
        return behaviour(body, len(seen))
    return httpx.MockTransport(handle)


def events(pieces, usage=None):
    """A streamed reply: one "data:" line per piece, then the token counts, then [DONE]."""
    lines = [f"data: {json.dumps({'choices': [{'delta': {'content': p}}]})}\n\n" for p in pieces]
    if usage:
        lines.append(f"data: {json.dumps({'choices': [], 'x_groq': {'usage': usage}})}\n\n")
    return "".join(lines) + "data: [DONE]\n\n"


def call(transport, stream=False, model="qwen/qwen3-32b"):
    pieces = []
    reply = llm.fast_chat([{"role": "user", "content": "q"}], model, 50, pieces.append if stream else None,
                          url="https://fake.example/openai/v1", key="gsk_test_key", transport=transport)
    return reply, pieces


seen.clear()
reply, _ = call(fake_server(lambda body, n: httpx.Response(200, json={
    "choices": [{"message": {"content": "SELECT 1"}}], "usage": {"prompt_tokens": 12, "completion_tokens": 3}})))
request = seen[0]
check("a normal reply is read, with its token counts", reply.text == "SELECT 1" and reply.prompt_tokens == 12
      and reply.output_tokens == 3, repr(reply.text))
check("the request: the right address, the key, temperature 0, Qwen3 told not to think",
      request["path"] == "/openai/v1/chat/completions" and request["auth"] == "Bearer gsk_test_key"
      and request["body"]["temperature"] == 0 and request["body"].get("reasoning_effort") == "none")

seen.clear()
reply, pieces = call(fake_server(lambda body, n: httpx.Response(
    200, text=events(["Revenue was ", "KES 11.8M", " in July."], {"prompt_tokens": 40, "completion_tokens": 9}),
    headers={"content-type": "text/event-stream"})), stream=True)
check("a streamed reply arrives piece by piece, and in full", pieces == ["Revenue was ", "KES 11.8M", " in July."]
      and reply.text == "Revenue was KES 11.8M in July." and reply.output_tokens == 9, repr(pieces))

reply, pieces = call(fake_server(lambda body, n: httpx.Response(
    200, text=events(["<thi", "nk>", "secret plan", "</think>", "The answer."]))), stream=True)
check("a 'thinking' block is never shown, and removed from the reply", "".join(pieces) == "The answer."
      and reply.text == "The answer.", repr("".join(pieces)))

busy, message = raises(llm.Busy, lambda: call(fake_server(lambda body, n: httpx.Response(
    429, json={"error": {"message": "Rate limit reached"}}))))
check("'too many requests' (the free limit) -> Busy", busy, message)
refused, message = raises(PermissionError, lambda: call(fake_server(lambda body, n: httpx.Response(
    401, json={"error": {"message": "Invalid API Key"}}))))
check("a refused key -> PermissionError, with a plain message", refused and "key" in message.lower(), message)

seen.clear()
reply, _ = call(fake_server(lambda body, n: (
    httpx.Response(400, json={"error": {"message": "model does not support thinking"}}) if "reasoning_effort" in body
    else httpx.Response(200, json={"choices": [{"message": {"content": "SELECT 2"}}]}))))
check("a model without the 'don't think' option: asked again without it", reply.text == "SELECT 2"
      and len(seen) == 2 and "reasoning_effort" not in seen[1]["body"])
seen.clear()
call(fake_server(lambda body, n: httpx.Response(200, json={"choices": [{"message": {"content": "x"}}]})),
     model="openai/gpt-oss-120b")
check("GPT-OSS (fast mode's model) is told to think 'low', with extra room so answers aren't cut off",
      seen[0]["body"].get("reasoning_effort") == "low" and seen[0]["body"]["max_tokens"] == 50 + llm.THINKING_ROOM,
      f"max_tokens {seen[0]['body']['max_tokens']}")
check("fast mode's model in client.toml is a GPT-OSS model (Groq's prompt caching)", "gpt-oss" in client.AI_FAST_MODEL,
      client.AI_FAST_MODEL)
seen.clear()
call(fake_server(lambda body, n: httpx.Response(200, json={"choices": [{"message": {"content": "x"}}]})),
     model="some-other-model")
check("other models aren't sent a thinking option", "reasoning_effort" not in seen[0]["body"]
      and seen[0]["body"]["max_tokens"] == 50)
failed, message = raises(RuntimeError, lambda: call(fake_server(lambda body, n: httpx.Response(
    500, text="upstream exploded"))))
check("a server error -> a plain RuntimeError", failed and "500" in message, message)


# ---------------------------------------------------------------------------------------
print("\n3. The agent turns those problems into plain answers")
restore()
keys.groq_key = lambda: "gsk_test_key"


def busy_server(*a, **k):
    raise llm.Busy("limit")


llm.fast_chat = busy_server
answer = agent.ask("How much did we sell in July?", ALL, mode="fast", knowledge=[], audit=False)
check("fast mode at its free limit -> 'failed' with the plain 'limit used up' message",
      answer.status == "failed" and answer.text == agent.FAST_BUSY and answer.mode == "fast", answer.text[:70])
keys.groq_key = lambda: ""
answer = agent.ask("How much did we sell in July?", ALL, mode="fast", knowledge=[], audit=False)
check("fast mode without a key -> 'failed', saying a key is needed", answer.status == "failed"
      and "Groq key" in answer.text, answer.text[:70])
check("...and the model's name and mode are recorded", answer.model == client.AI_FAST_MODEL and answer.mode == "fast")
restore()


# ---------------------------------------------------------------------------------------
print("\n4. The settings reader (helpers/keys.py)")
neon = {"connections": {"kovela": {"host": "ep-x.neon.tech", "port": 5432, "database": "neondb", "username": "kovela_app",
                                   "password": "p", "query": {"sslmode": "require"}},
                        "kovela_ai": {"host": "localhost", "port": 5432, "database": "d", "username": "u", "password": "p"}},
        "groq": {"api_key": " gsk_abc "}, "app": {"public_demo": True}}
keys.settings = lambda: neon
check("Neon's 'query = { sslmode = \"require\" }' is passed on to psycopg2",
      keys.connect_args("kovela").get("sslmode") == "require")
check("a local login has no sslmode added", "sslmode" not in keys.connect_args("kovela_ai"))
check("the Groq key is read (spaces trimmed)", keys.groq_key() == "gsk_abc")
check("the public-demo flag is read", keys.public_demo() is True)
keys.settings = lambda: {}
check("no settings at all -> no key, not the public demo", keys.groq_key() == "" and keys.public_demo() is False)
missing, _ = raises(KeyError, lambda: keys.connect_args("kovela"))
check("a missing login -> KeyError (which the callers handle)", missing)
restore()
check("on this computer: not the public demo", keys.public_demo() is False)


# ---------------------------------------------------------------------------------------
print("\n5. The lookup: one index file per embedding engine")
check("Ollama's index is ai/index.npz", retrieve.index_path("ollama").name == "index.npz")
check("FastEmbed's index is ai/index-fastembed.npz", retrieve.index_path("fastembed").name == "index-fastembed.npz")
llm._ollama_has_embedder = lambda: False                 # pretend this is the website (no Ollama)
check("without Ollama, the lookup uses FastEmbed", llm.embedder() == "fastembed")
vectors = llm.embed(["How much Panadol did Westlands sell?"], kind="query")
check("FastEmbed gives 768 numbers per text", len(vectors) == 1 and len(vectors[0]) == 768)
restore()


# ---------------------------------------------------------------------------------------
if "--with-model" in sys.argv:
    print("\n6. Real calls: Ollama's OpenAI-style API standing in for Groq (a few minutes)")
    ready, problem = llm.is_running()
    if not ready:
        check("Ollama is running", False, problem)
    else:
        stand_in = {"url": "http://localhost:11434/v1", "key": "ollama"}
        # Groq answers in seconds, so fast mode gives up after 60 s. The laptop standing in for it
        # needs far longer (measured: 3.5-10 minutes for the 3,725-token SQL prompt while other
        # tests ran), so the stand-in gets a longer limit. The first run failed on exactly this.
        real_limit, llm.FAST_TIME_LIMIT_SECONDS = llm.FAST_TIME_LIMIT_SECONDS, 900
        reply = llm.fast_chat([{"role": "user", "content": "Reply with just the word: hello"}], client.AI_MODEL, 20,
                              **stand_in)
        check("a plain call works end to end", "hello" in reply.text.lower(), f"{reply.text!r}, {reply.seconds} s")
        pieces = []
        reply = llm.fast_chat([{"role": "user", "content": "Count from 1 to 5, separated by spaces."}], client.AI_MODEL,
                              30, pieces.append, **stand_in)
        check("a streamed call arrives in pieces", len(pieces) > 1 and "5" in reply.text, f"{len(pieces)} pieces")

        # A whole question through the agent in fast mode, with the stand-in as "Groq"
        keys.groq_key = lambda: "test-key"
        client.AI_FAST_URL, client.AI_FAST_MODEL = stand_in["url"], client.AI_MODEL
        streamed = []
        answer = agent.ask("How much revenue did we make in July?", ALL, mode="fast", audit=False,
                           stream=lambda kind, value: streamed.append(kind))
        figure = answer.frame.iloc[0, 0] if answer.frame is not None and not answer.frame.empty else None
        check("the agent answers a whole question in fast mode", answer.status == "answered" and answer.mode == "fast",
              f"{answer.status}, {answer.seconds} s: {answer.text[:80]}")
        check("...with the right number (KES 11,805,473 in July)", figure is not None
              and abs(float(figure) - 11805473.27) < 1, str(figure))
        check("...and the explanation streamed to the page", "text" in streamed and "table" in streamed)
        llm.FAST_TIME_LIMIT_SECONDS = real_limit
        restore()

print(f"\n{failures} failure(s)")
sys.exit(1 if failures else 0)
