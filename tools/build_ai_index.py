"""Build the Ask Kovela lookup index (the "R" in RAG) from the knowledge files.

    python tools/build_ai_index.py

Run it after editing anything in ai/knowledge/, or after loading new data (product, branch or
supplier names may have changed). It takes about a minute. Needs PostgreSQL running, and Ollama
for the normal index. Without Ollama (the demo website) it uses FastEmbed's copy of the same
embedding model and saves a separate file; the Ask Kovela page builds that one by itself.

WHAT IT DOES
    1. Reads the knowledge files in ai/knowledge/:
         tables.md        table cards (one per ai view)
         glossary.md      business definitions
         examples.jsonl   worked examples: a question and the SQL that answers it
         nicknames.toml   what people say -> what the data calls it
    2. CHECKS every worked example: its SQL must pass the guard and run on the AI's login. A broken
       example would teach the AI a mistake, so the build stops if one fails.
    3. Asks nomic-embed-text for an embedding of every piece (a list of 768 numbers that captures
       its meaning). For an example, only the QUESTION is embedded, because the lookup compares
       questions with questions.
    4. Builds the NAME INDEX from the database: every product (and its generic name), category,
       branch and supplier, plus the nicknames. Nicknames that point at something that doesn't
       exist are reported and left out.
    5. Saves it all in one file (numpy's format): ai/index.npz, or ai/index-fastembed.npz when
       FastEmbed did the embeddings (retrieve.index_path()). retrieve.py reads it.

The index is rebuilt from scratch every time, so it never drifts out of step with the files.
"""

import datetime as dt
import json
import sys
import tomllib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))      # so "helpers" can be imported when run from anywhere

from helpers import client, keys           # noqa: E402
from helpers.ai import llm, retrieve        # noqa: E402
from helpers.ai.run import run_sql          # noqa: E402

KNOWLEDGE = ROOT / "ai" / "knowledge"


def cards(path):
    """Split a markdown file into (title, text) pieces at every '## ' heading."""
    pieces = []
    for block in path.read_text(encoding="utf-8").split("\n## ")[1:]:
        title, _, body = block.partition("\n")
        pieces.append((title.strip(), f"## {title.strip()}\n{body.strip()}"))
    return pieces


def all_branch_ids():
    """Every branch id, read through the AI's login with a filter that lets them all through."""
    import psycopg2
    with psycopg2.connect(**keys.connect_args("kovela")) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT array_agg(source_id ORDER BY source_id) FROM raw.branches")
            return cursor.fetchone()[0]


def name_index(branches):
    """Every name the AI might need to write exactly, from the database, plus the nicknames."""
    def column(sql):
        result = run_sql(sql, branches)
        if not result.ok:
            raise RuntimeError(f"Couldn't read names: {result.reason}")
        return result.frame

    products = column("SELECT product, generic_name FROM ai.products ORDER BY product")
    names = {
        "product": products["product"].tolist(),
        "generic": sorted(set(products["generic_name"].dropna())),
        "category": column("SELECT DISTINCT category FROM ai.products WHERE category IS NOT NULL ORDER BY 1")["category"].tolist(),
        "branch": column("SELECT branch FROM ai.branches ORDER BY 1")["branch"].tolist(),
        "supplier": column("SELECT supplier FROM ai.suppliers ORDER BY 1")["supplier"].tolist(),
        "products_of": {g: sorted(products.loc[products.generic_name == g, "product"]) for g in set(products["generic_name"].dropna())},
        "nicknames": [],
    }
    nicknames = tomllib.loads((KNOWLEDGE / "nicknames.toml").read_text(encoding="utf-8"))
    targets = {"products": set(names["product"]) | set(names["generic"]),
               "branches": set(names["branch"]), "suppliers": set(names["supplier"])}
    for group, pairs in nicknames.items():
        for nickname, real in pairs.items():
            if real in targets.get(group, set()):
                names["nicknames"].append([nickname, real, group])
            else:
                print(f"  ! nickname '{nickname}' points at '{real}', which isn't in the data: left out")
    return names


def build(verbose=True):
    say = print if verbose else (lambda *a, **k: None)
    branches = all_branch_ids()

    # --- 1-2. Read the knowledge, and check every worked example ---------------------------
    tables = cards(KNOWLEDGE / "tables.md")
    glossary = cards(KNOWLEDGE / "glossary.md")
    examples = [json.loads(line) for line in (KNOWLEDGE / "examples.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    say(f"Read {len(tables)} table cards, {len(glossary)} glossary entries, {len(examples)} worked examples")
    for e in examples:
        if e["sql"].startswith("CANNOT"):
            continue
        result = run_sql(e["sql"], branches)
        if not result.ok:
            raise RuntimeError(f"Worked example is broken, fix it first:\n  {e['question']}\n  {result.stage}: {result.reason}")
    say("All worked examples pass the guard and run")

    # --- 3. Embeddings ---------------------------------------------------------------------
    kinds = ["table"] * len(tables) + ["glossary"] * len(glossary) + ["example"] * len(examples)
    titles = [t for t, _ in tables] + [t for t, _ in glossary] + [e["question"] for e in examples]
    texts = [x for _, x in tables] + [x for _, x in glossary] + [e["sql"] for e in examples]
    to_embed = [x for _, x in tables] + [x for _, x in glossary] + [e["question"] for e in examples]
    engine = llm.embedder()          # Ollama's nomic model, or FastEmbed's copy where there's no Ollama
    model_name = client.AI_EMBED_MODEL if engine == "ollama" else client.AI_FAST_EMBED_MODEL
    vectors = np.array(llm.embed(to_embed, kind="document"), dtype=np.float32)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)      # so similarity is a plain dot product
    say(f"Embedded {len(vectors)} pieces with {model_name} ({engine})")

    # --- 4. Name index ---------------------------------------------------------------------
    names = name_index(branches)
    say(f"Name index: {len(names['product'])} products, {len(names['category'])} categories, "
        f"{len(names['branch'])} branches, {len(names['supplier'])} suppliers, {len(names['nicknames'])} nicknames")

    # --- 5. Save ---------------------------------------------------------------------------
    # Written to a temporary file first, then swapped in, so a question asked during the build
    # never reads a half-written index
    path = retrieve.index_path(engine)
    partial = path.with_name(path.stem + ".partial.npz")
    np.savez(partial, kinds=np.array(kinds), titles=np.array(titles), texts=np.array(texts), vectors=vectors,
             names=np.array(json.dumps(names)), embed_model=np.array(model_name), engine=np.array(engine),
             built_at=np.array(dt.datetime.now().isoformat(timespec="seconds")))
    partial.replace(path)
    say(f"Saved {path.relative_to(ROOT)}")


def add_example(question, sql):
    """Add an approved answer (from the page's review list) as a worked example, then rebuild.

    The SQL is checked first, exactly like the others; a broken one is refused, not added."""
    result = run_sql(sql, all_branch_ids())
    if not result.ok:
        raise ValueError(f"That query doesn't run any more ({result.reason}), so it wasn't added.")
    with (KNOWLEDGE / "examples.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"question": " ".join(question.split()), "sql": " ".join(sql.split())}, ensure_ascii=False) + "\n")
    build(verbose=False)


if __name__ == "__main__":
    try:
        build()
    except RuntimeError as problem:      # a clear message instead of a long error report
        sys.exit(str(problem))
