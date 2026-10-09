"""The lookup (the "R" in RAG): find what the AI needs to answer THIS question.

WHAT lookup(question, branch_ids, parts) RETURNS
    "examples"  the 2 worked examples whose questions are closest in meaning to this one
    "glossary"  the 4 business definitions closest to it
    "names"     the real names of things the question mentions: products, medicines, categories,
                branches and suppliers, including nicknames ("Panadol" -> Paracetamol) and small
                typos ("paracetomol")
    Only the parts listed in `parts` are looked up (client.toml [ai] knowledge).

HOW "CLOSEST IN MEANING" WORKS
    tools/build_ai_index.py stored an embedding (768 numbers) for every piece of knowledge in
    the index file. Here the question gets its own embedding, and we measure how closely it points
    the same way as each piece (cosine similarity: a dot product, because all embeddings are
    scaled to length 1). The highest scores win. It's a few lines of numpy; no extra database.

ONE INDEX FILE PER EMBEDDING ENGINE (index_path())
    ai/index.npz            made with Ollama's nomic-embed-text (a computer with Ollama)
    ai/index-fastembed.npz  made with FastEmbed's copy of the same model (the demo website)
    The two give very slightly different numbers, and the question must be embedded the same way
    as the knowledge, so each engine has its own file. Neither is kept in git: they're rebuilt.

HOW NAMES ARE SPOTTED
    Plain matching, not AI: lower-case the question and look for each name as a whole word. A
    medicine without a strength ("paracetamol") matches its generic name, which covers every
    strength. Close spellings of medicine and category names are caught with difflib.

The table cards are NOT looked up: all of them are in the fixed instructions (prompts.SYSTEM),
because Ollama reuses that from memory, which makes it free (see llm.py).
"""

import difflib
import json
import re
from pathlib import Path

import numpy as np

from helpers.ai import llm

AI_FOLDER = Path(__file__).resolve().parents[2] / "ai"
HOW_MANY = {"examples": 2, "glossary": 4}   # 2 examples: each one adds about 4 s on this laptop
_cache = {"key": None, "data": None}


def index_path(engine=None):
    """The index file for this embedding engine ("ollama" or "fastembed"; default: the one in use here)."""
    engine = engine or llm.embedder()
    return AI_FOLDER / ("index.npz" if engine == "ollama" else f"index-{engine}.npz")


def load_index():
    """The index, read from disk once and again only when the file (or the engine) changes."""
    path = index_path()
    if not path.exists():
        raise FileNotFoundError("The lookup index hasn't been built. Run: python tools/build_ai_index.py")
    key = (path, path.stat().st_mtime)
    if _cache["key"] != key:
        with np.load(path) as f:
            _cache["data"] = {
                "kinds": f["kinds"], "titles": f["titles"], "texts": f["texts"], "vectors": f["vectors"],
                "names": json.loads(str(f["names"])),
            }
        _cache["key"] = key
    return _cache["data"]


def lookup(question, branch_ids, parts):
    index = load_index()
    found = {}
    if "examples" in parts or "glossary" in parts:
        query = np.array(llm.embed([question], kind="query")[0], dtype=np.float32)
        scores = index["vectors"] @ (query / np.linalg.norm(query))
        if "examples" in parts:
            found["examples"] = [{"question": str(index["titles"][i]), "sql": str(index["texts"][i])}
                                 for i in _best(index, scores, "example", HOW_MANY["examples"])]
        if "glossary" in parts:
            found["glossary"] = [str(index["texts"][i]) for i in _best(index, scores, "glossary", HOW_MANY["glossary"])]
    if "names" in parts:
        found["names"] = spot_names(question, index["names"])
    return found


def _best(index, scores, kind, how_many):
    """Positions of the highest-scoring pieces of one kind."""
    positions = np.where(index["kinds"] == kind)[0]
    return positions[np.argsort(-scores[positions])][:how_many]


def _mentions(text, term):
    """Is `term` in `text` as a whole word (or words)?"""
    return re.search(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", text) is not None


def spot_names(question, names):
    """Lines like "'panadol' means generic_name 'Paracetamol' (...)" for each name in the question."""
    text = question.lower()
    words = re.findall(r"[a-z][a-z/-]{3,}", text)
    lines, seen = [], set()

    def add(line):
        if line not in seen:
            seen.add(line)
            lines.append(line)

    def generic_line(said, generic):
        products = names["products_of"].get(generic, [])
        if len(products) == 1:
            add(f"'{said}' means product = '{products[0]}'")
        else:
            add(f"'{said}' means generic_name = '{generic}' in ai.products (every strength: "
                + ", ".join(f"'{p}'" for p in products) + ")")

    # Exact products first ("Paracetamol 500mg"); then medicines without a strength
    exact = [p for p in names["product"] if _mentions(text, p)]
    for p in exact:
        add(f"'{p}' means product = '{p}'")
    medicines = [g.lower() for g in names["generic"] if _mentions(text, g)]
    for generic in names["generic"]:
        if generic.lower() in medicines and not any(p.lower().startswith(generic.lower()) for p in exact):
            generic_line(generic.lower(), generic)
    # Nicknames ("Panadol", "town branch", "Savannah"); one line per real name is enough
    targets = set()
    for nickname, real, group in names["nicknames"]:
        if (group, real) not in targets and _mentions(text, nickname):
            targets.add((group, real))
            if group == "products":
                if real in names["generic"]:
                    generic_line(nickname, real)
                else:
                    add(f"'{nickname}' means product = '{real}'")
            elif group == "branches":
                add(f"'{nickname}' means branch = '{real}'")
            else:
                add(f"'{nickname}' means supplier = '{real}'")
    # Categories ("antimalarials", "antibiotic", "vitamins")
    for category in names["category"]:
        first_word = category.lower().split()[0]
        singular = first_word.rstrip("s")
        # "antibiotic" counts, but not the "vitamin" in "Vitamin C" (that's a medicine, matched above)
        singular_counts = _mentions(text, singular) and not any(singular in m for m in medicines)
        if _mentions(text, category) or _mentions(text, first_word) or singular_counts:
            add(f"'{first_word}' means category = '{category}'")
    # Branches and suppliers by their own names
    for branch in names["branch"]:
        if _mentions(text, branch):
            add(f"'{branch.lower()}' means branch = '{branch}'")
    for supplier in names["supplier"]:
        if _mentions(text, supplier):
            add(f"'{supplier.lower()}' means supplier = '{supplier}'")
    # Small spelling mistakes in medicine and category names ("paracetomol", "antibiotcs")
    if not lines:
        single_word = {g.lower(): g for g in names["generic"] if " " not in g and "/" not in g}
        categories = {c.lower().split()[0]: c for c in names["category"]}
        for word in words:
            match = difflib.get_close_matches(word, list(single_word) + list(categories), n=1, cutoff=0.85)
            if match and match[0] in single_word:
                generic_line(word, single_word[match[0]])
            elif match:
                add(f"'{word}' means category = '{categories[match[0]]}'")
    return lines
