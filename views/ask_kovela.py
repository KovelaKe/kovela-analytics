"""Ask Kovela: ask a question in plain words, get the answer, the numbers and the query behind it.

The engine is in helpers/ai/ (agent.py ties it together). This page only:
    1. offers the two modes, Fast and Private, as a switch (helpers/ai/modes.py decides which are
       available here; Fast only ever works on the fictional demo data)
    2. collects the question (typed, or one of the examples clicked)
    3. works out which branches the answer may use (the branch picker; later, the login)
    4. asks the agent, showing each stage while it works
    5. shows each answer as a card: the explanation with its key figures highlighted, the numbers,
       and "How this was worked out" (the SQL, the timings, what the lookup found)
    6. saves 👍 / 👎 to the audit log, and lets the owner turn a 👍 answer into a worked example
       (that's how it gets better with use, without any training). On the public demo website
       ([app] public_demo = true) that owner list is hidden: anyone can open the site.

In private mode everything runs on this computer. In both modes the AI can only read, through the
guard and its read-only login.
"""

import datetime as dt
import numbers
from html import escape as esc

import pandas as pd
import sqlglot
import streamlit as st

from helpers import client, keys
from helpers import components as ui
from helpers.ai import agent, llm, modes, retrieve
from helpers.filters import ALL
from helpers.format import kes, long_date

conn = st.connection("kovela", type="sql")  # the app's own login (for branch names); the AI uses its own

EXAMPLES = [
    "Which branch sold the most last month?",
    "What are our top 5 products by profit?",
    "How much stock expires in the next 60 days?",
    "Which suppliers deliver late most often?",
    "How much Panadol did Westlands sell in July?",
    "What went missing at the last stock count?",
]
KEEP = 10                       # answers kept on the page (all of them are in the audit log)
MONEY_WORDS = ("revenue", "profit", "value", "spend", "spent", "cost", "amount", "price", "discount", "kes", "sales_value")
SHARE_WORDS = ("pct", "percent", "share", "margin", "rate")

# ===========================================================================
# Who may see what: the branch picker (shared with every page). Once logins exist, a branch
# manager's picker is locked to their own branch (ASK_KOVELA_PLAN.md section 7).
# ===========================================================================
branches = conn.query("SELECT source_id, branch_name FROM raw.branches ORDER BY branch_code", ttl=600)
branches["short"] = branches["branch_name"].map(client.short_branch)

# ===========================================================================
# Which modes can run here? Fast needs the demo data and a Groq key; Private needs Ollama.
# (On the public demo website only Fast is possible: there's no Ollama there.)
# ===========================================================================
ready = modes.available()                                  # {"fast": (ok, why not), "private": (ok, why not)}
usable = [m for m in modes.MODES if ready[m][0]]
PUBLIC = keys.public_demo()
EYEBROW = {"private": "Private AI, on this computer", "fast": "Fast AI, in the cloud · demo data"}
ICON = {"fast": ":material/bolt:", "private": ":material/lock:"}

head, picker = st.columns([1, 1.35], vertical_alignment="bottom")
with picker:
    with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
        if len(usable) > 1:
            # The switch. A mode that stopped being available (Ollama closed) falls back to one that is.
            if st.session_state.get("ai_mode") not in usable:
                st.session_state["ai_mode"] = modes.starting_mode(usable)
            st.segmented_control("AI model", usable, key="ai_mode", required=True, label_visibility="collapsed",
                                 format_func=lambda m: f"{ICON[m]} {modes.LABEL[m]}",
                                 help="Fast: a bigger model in the cloud, on the demo data only. "
                                      "Private: the model on this computer; nothing leaves it.")
        st.selectbox("Branch", [ALL, *branches["short"]], key="branch", label_visibility="collapsed", width=170)
mode = st.session_state["ai_mode"] if len(usable) > 1 else (usable[0] if usable else client.AI_MODE)
choice = st.session_state.get("branch", ALL)
branch_ids = branches["source_id"].tolist() if choice == ALL else branches.loc[branches["short"] == choice, "source_id"].tolist()
scope = "All branches" if choice == ALL else f"{choice} branch"
with head:
    st.html(ui.page_header(f"<b>{esc(scope)}</b> · {EYEBROW[mode]}", "Ask Kovela"))

if mode == "fast":
    FOOTNOTE = ui.footnote(
        f"In fast mode, Ask Kovela sends your question, its worked examples and the result rows to Groq's "
        f"cloud model ({esc(client.AI_FAST_MODEL)}). That's only allowed on this fictional demo data: for a real "
        "pharmacy it runs in private mode, on their own computer, and nothing leaves it. It can only read, and "
        "only the branches picked above. Every question is kept in the audit log, so don't type personal "
        f"information. Check the numbers table before acting on an answer. {client.demo_note()}")
else:
    FOOTNOTE = ui.footnote(
        f"Ask Kovela runs on this computer ({esc(client.AI_MODEL)} through Ollama): nothing is sent to the "
        "internet. It can only read, and only the branches picked above. Every question, query and answer "
        f"is kept in the audit log. Check the numbers table before acting on an answer. {client.demo_note()}")

# ===========================================================================
# No mode available: say why, in plain words (the rest of the dashboard still works)
# ===========================================================================
if not usable:
    why = ready["private"][1]
    if client.DEMO and modes.is_demo_data():               # on the demo data, fast mode is the other way in
        why += " Or, for fast mode: " + ready["fast"][1][:1].lower() + ready["fast"][1][1:]
    with st.container(key="k_card_offline"):
        st.html(ui.card_head("Ask Kovela isn't available right now",
                             f"{esc(why)} The rest of the dashboard works as normal."))
    st.html(FOOTNOTE)
    st.stop()


# ===========================================================================
# The lookup needs its index. On a computer: python tools/build_ai_index.py (until then Ask
# Kovela still works, just less well). On the demo website there's no terminal, so the first
# visit builds it, once for the whole server (st.cache_resource), with FastEmbed.
# ===========================================================================
@st.cache_resource(show_spinner="Getting Ask Kovela ready for its first question (about a minute, once)…")
def _build_lookup(engine):
    """Build the index for this embedding engine. Returns "" if it worked, or what went wrong."""
    try:
        from tools.build_ai_index import build
        build(verbose=False)
        return ""
    except Exception as problem:
        return str(problem)


lookup_problem = ""
if not retrieve.index_path().exists() and llm.embedder() == "fastembed":
    lookup_problem = _build_lookup("fastembed")
knowledge = None if retrieve.index_path().exists() else []

# ===========================================================================
# The question box, and example questions to click
# ===========================================================================
def _pick_example():
    """An example was clicked: ask it, and clear the selection so it can be clicked again."""
    st.session_state["ask_pending"] = st.session_state.get("ask_example")
    st.session_state["ask_example"] = None


with st.container(key="k_card_ask"):
    with st.form("ask_form", border=False, clear_on_submit=True):
        box, button = st.columns([1, 0.14], vertical_alignment="bottom", gap="small")
        typed = box.text_input(
            "Your question",
            placeholder="Ask about sales, products, customers, stock, expiry, stock counts, suppliers or transfers",
            max_chars=agent.MAX_QUESTION_LENGTH,
            label_visibility="collapsed",
        )
        sent = button.form_submit_button("Ask", type="primary", width="stretch")
    st.html('<div class="k-ask-try">Try one of these</div>')
    st.pills("Examples", EXAMPLES, key="ask_example", on_change=_pick_example, label_visibility="collapsed")
    st.html(f'<p class="k-mode-note"><b>{modes.LABEL[mode]} mode.</b> {esc(modes.ABOUT[mode])}</p>')
    if knowledge == [] and lookup_problem:
        st.html(ui.footnote("The lookup couldn't be prepared, so answers may be less accurate. "
                            f"({esc(lookup_problem[:160])})"))
    elif knowledge == []:
        st.html(ui.footnote("The lookup index hasn't been built yet, so answers may be less accurate. "
                            "Run <b>python tools/build_ai_index.py</b> once."))

history = st.session_state.setdefault("ask_answers", [])
question = st.session_state.pop("ask_pending", None) or (typed if sent else None)

# ===========================================================================
# Ask the agent, showing each stage while it works
# ===========================================================================
if question and question.strip():
    working, live_text, live_table = st.empty(), st.empty(), st.empty()
    written = []

    def _stream(kind, value):
        """Show the numbers as soon as the query works, and the explanation word by word."""
        if kind == "table" and value is not None and not value.empty:
            live_table.dataframe(value.head(50), hide_index=True, width="stretch")
        elif kind == "text":
            written.append(value)
            live_text.html(ui.answer_text("".join(written), marks=0))

    with working.status("Reading your question…", expanded=False) as status:
        answer = agent.ask(question, branch_ids, knowledge=knowledge, stream=_stream, mode=mode,
                           progress=lambda note: status.update(label=f"{note}…"))
    working.empty()
    live_text.empty()
    live_table.empty()
    number = st.session_state.get("ask_count", 0) + 1
    st.session_state["ask_count"] = number
    history.insert(0, {"n": number, "answer": answer, "scope": scope, "at": dt.datetime.now()})
    del history[KEEP:]


# ===========================================================================
# Showing an answer
# ===========================================================================
def _label(column):
    """'total_revenue' -> 'Total revenue'; 'margin_pct' -> 'Margin %'."""
    words = str(column).replace("_", " ").strip()
    words = words.removesuffix(" pct") + " %" if words.endswith(" pct") else words
    return words[:1].upper() + words[1:]


def _kind(column):
    name = str(column).lower()
    if any(w in name for w in SHARE_WORDS):
        return "share"
    if any(w in name for w in MONEY_WORDS):
        return "money"
    return ""


def _figure(column, value):
    """One value written for people: KES 3.1M, 45.6%, 1,234, 1 Aug 2026."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "–"
    if isinstance(value, (dt.date, pd.Timestamp)):
        return long_date(value)
    if isinstance(value, numbers.Number) and not isinstance(value, bool):   # includes numpy's numbers
        kind = _kind(column)
        if kind == "money":
            return kes(value)
        if kind == "share":
            return f"{value:.1f}%"
        return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"
    return str(value)


def _table(frame):
    """The result as a sortable table, with readable column names and number formats."""
    config = {}
    for column in frame.columns:
        if pd.api.types.is_numeric_dtype(frame[column]) and not pd.api.types.is_bool_dtype(frame[column]):
            kind = _kind(column)
            config[column] = st.column_config.NumberColumn(
                _label(column) + (" (KES)" if kind == "money" else ""),
                format="%.1f%%" if kind == "share" else "localized")
        else:
            config[column] = st.column_config.Column(_label(column))
    st.dataframe(frame, hide_index=True, width="stretch", column_config=config,
                 height=min(38 + 35 * len(frame), 420))


def _ask_again(question):
    st.session_state["ask_pending"] = question


def _save_thumbs(log_id, key):
    value = st.session_state.get(key)
    agent.save_feedback(log_id, None if value is None else ("up" if value == 1 else "down"))


def _method(a, scope_text):
    """'How this was worked out': the checks, the timings, the SQL and what the lookup found."""
    t = a.timings
    tries = "1 try" if a.attempts == 1 else f"{a.attempts} tries"
    where = {"fast": "in the cloud (Groq, fast mode)", "private": "on this computer (private mode)"}.get(a.mode, "")
    checking = f"checking it fits the question {t['checking']:.0f} s, " if t.get("checking") else ""
    parts = [f"Written by <b>{esc(a.model)}</b> {where}." if a.model and where else "",
             f"The query was checked by the guard and run read-only on <b>{esc(scope_text.lower())}</b> "
             f"({tries}). It took <b>{a.seconds:.0f} seconds</b>: looking up {t.get('lookup', 0):.0f} s, "
             f"writing the query {t.get('writing SQL', 0):.0f} s, the database {t.get('database', 0):.1f} s, "
             f"{checking}explaining {t.get('explaining', 0):.0f} s."]
    if a.checked == "corrected":
        parts.append("On checking its first result against the question, it corrected its own query.")
    if a.capped:
        parts.append(f"The answer was cut off at {client.AI_MAX_ROWS:,} rows.")
    if a.status != "answered" and a.reason:
        parts.append(f"Why there's no answer: {esc(a.reason)}")
    st.html(f'<p class="k-method">{" ".join(p for p in parts if p)}</p>')
    if a.sql:
        try:
            pretty = sqlglot.transpile(a.sql, read="postgres", write="postgres", pretty=True)[0]
        except Exception:
            pretty = a.sql
        st.code(pretty, language="sql", wrap_lines=True)
    found = a.lookup or {}
    lines = []
    if found.get("names"):
        lines.append("<b>Names it recognised</b><ul>" + "".join(f"<li>{esc(n)}</li>" for n in found["names"]) + "</ul>")
    if found.get("glossary"):
        titles = [g.splitlines()[0].removeprefix("## ") for g in found["glossary"]]
        lines.append("<b>Definitions it used</b><ul>" + "".join(f"<li>{esc(x)}</li>" for x in titles) + "</ul>")
    if found.get("examples"):
        lines.append("<b>Similar questions it learned from</b><ul>"
                     + "".join(f"<li>{esc(e['question'])}</li>" for e in found["examples"]) + "</ul>")
    if lines:
        st.html(f'<div class="k-method">{"".join(lines)}</div>')


def show(entry):
    a, n = entry["answer"], entry["n"]
    with st.container(key=f"k_card_answer_{n}"):
        st.html(ui.asked(a.question, f"<b>You asked</b> · {entry['at']:%H:%M} · {esc(entry['scope'])}"))
        if a.status == "answered":
            st.html(ui.answer_text(a.text or "Here's what the data shows."))
        else:
            hint = "" if a.status == "declined" else " Try asking it another way, or about one thing at a time."
            st.html(ui.answer_text((a.text or agent.CANT_ANSWER) + hint, quiet=True))

        tags_column, thumbs_column = st.columns([1, 0.2], vertical_alignment="center")
        kind = {"answered": "", "declined": "quiet"}.get(a.status, "bad")
        label = {"answered": "Answered", "declined": "Can't answer that", "blocked": "Blocked by the guard",
                 "failed": "No answer"}.get(a.status, a.status)
        tags = [(label, kind), (f"{a.seconds:.0f} s", "quiet")]
        if a.mode in modes.LABEL:                     # which model answered: Fast (cloud) or Private
            tags.append((modes.LABEL[a.mode], "quiet"))
        if a.mode in modes.LABEL:                     # which model answered: Fast (cloud) or Private
            tags.append((modes.LABEL[a.mode], "quiet"))
        if a.attempts > 1:
            tags.append((f"{a.attempts} tries", "quiet"))
        if a.checked == "corrected":
            tags.append(("Corrected itself", "quiet"))
        tags_column.html(ui.answer_tags(tags))
        if a.log_id is not None and a.status == "answered":
            with thumbs_column, st.container(horizontal=True, horizontal_alignment="right"):
                st.feedback("thumbs", key=f"thumbs_{n}", on_change=_save_thumbs, args=(a.log_id, f"thumbs_{n}"))

        if a.status == "answered" and a.frame is not None:
            frame = a.frame
            if frame.empty:
                st.html(ui.footnote("No rows matched the question."))
            elif len(frame) == 1 and len(frame.columns) <= 4:
                st.html(ui.answer_values([(_label(c), _figure(c, v)) for c, v in frame.iloc[0].items()]))
            else:
                _table(frame)
        # A vague question ("best product") was answered by revenue; offer the other measures
        if a.status == "answered" and a.alternatives:
            with st.container(horizontal=True):
                for i, other in enumerate(a.alternatives):
                    st.button(f"Show {other}", key=f"alt_{n}_{i}", on_click=_ask_again, args=(f"{a.question} ({other})",))
        if a.sql or a.lookup or a.reason:
            with st.expander("How this was worked out"):
                _method(a, entry["scope"])


# ===========================================================================
# The answers, newest first (or what Ask Kovela can do, before the first question)
# ===========================================================================
if history:
    for entry in history:
        show(entry)
else:
    with st.container(key="k_card_intro"):
        st.html(ui.card_head(
            "Ask about your pharmacy in plain words",
            "Kovela turns your question into a database query, checks it, runs it on read-only data and "
            "explains the answer in a sentence, with the numbers and the query underneath so you can check it."))
        st.html(ui.list_rows([
            {"name": "What it can answer", "meta": "Sales, products and profit, customers, stock, expiry, "
             "stock counts, suppliers and transfers, for the branches picked above", "value": "", "note": ""},
            {"name": "What it can't do", "meta": "Change anything, see customer names or supplier contacts, "
             + ("or use the internet. In private mode it runs entirely on this computer." if mode == "private" else
                "or reach the internet itself. In fast mode a cloud model writes the query, which is why it "
                "only runs on this fictional demo data."), "value": "", "note": ""},
            {"name": "How it gets better", "meta": "Mark answers 👍 or 👎. The owner can turn good answers into "
             "worked examples, which it learns from straight away.", "value": "", "note": ""},
        ]))

# ===========================================================================
# The owner's review list: 👍 answers can become worked examples; 👎 ones are checked.
# Hidden on the public demo website: a stranger must never be able to teach the AI.
# ===========================================================================
try:
    to_review = [] if PUBLIC else agent.answers_to_review()
except Exception:
    to_review = []
if to_review:
    with st.expander(f"Answers to review ({len(to_review)})"):
        st.html(ui.footnote("👍 answers can be added as worked examples: similar questions are then answered the "
                            "same way. Read the query first. 👎 answers are here so you can see what went wrong. "
                            "Once logins exist, only the owner sees this list."))
        for row in to_review:
            st.html(ui.asked(row["question"], f"<b>{'👍' if row['feedback'] == 'up' else '👎'}</b> · "
                                              f"{pd.Timestamp(row['asked_at']):%d %b %H:%M}"))
            if row["sql"]:
                st.code(row["sql"], language="sql", wrap_lines=True)
            with st.container(horizontal=True):
                if row["feedback"] == "up" and row["sql"] and row["status"] == "answered":
                    if st.button("Add as a worked example", key=f"add_{row['id']}", type="primary"):
                        try:
                            from tools.build_ai_index import add_example
                            with st.spinner("Adding it and rebuilding the lookup index…"):
                                add_example(row["question"], row["sql"])
                            agent.mark_reviewed(row["id"], "added")
                            st.rerun()
                        except Exception as problem:
                            st.error(str(problem))
                if st.button("Dismiss", key=f"dismiss_{row['id']}"):
                    agent.mark_reviewed(row["id"], "dismissed")
                    st.rerun()

st.html(FOOTNOTE)
