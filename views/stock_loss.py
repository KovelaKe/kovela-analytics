"""Stock loss: what goes missing between stock counts, where, and what keeps going missing."""

import functools
from html import escape as esc

import altair as alt
import pandas as pd
import streamlit as st

from helpers import charts, client
from helpers import components as ui
from helpers.filters import ALL, page_top, reset_branch_chart
from helpers.format import kes_compact, long_date, pct_change, short_date, signed_pct, signed_points
from helpers.sql import IN_PERIOD, make_ask
from helpers.theme import tokens

t = tokens()
conn = st.connection("kovela", type="sql")  # login details come from .streamlit/secrets.toml

f = page_top(conn, "Stock loss")
ask = make_ask(conn, f)

# ===========================================================================
# The questions this page asks the database
# ===========================================================================
# Every stock count result, per product per branch per count: what was missing
# (shrinkage) and what turned up that the records didn't show. Valued at cost.
ADJUST_SQL = """
    SELECT a.branch_source_id                                                            AS branch_id,
           a.product_source_id                                                           AS id,
           a.reference_source_id                                                         AS count_id,
           (a.adjustment_at AT TIME ZONE 'UTC')::date                                    AS counted_on,
           -COALESCE(SUM(a.quantity * a.unit_cost) FILTER (WHERE a.quantity < 0), 0)     AS lost,
           COALESCE(SUM(a.quantity * a.unit_cost) FILTER (WHERE a.quantity > 0), 0)      AS found,
           -COALESCE(SUM(a.quantity) FILTER (WHERE a.quantity < 0), 0)                   AS units_lost
    FROM raw.stock_adjustments a
    WHERE (a.adjustment_at AT TIME ZONE 'UTC')::date BETWEEN :start AND :end
      AND a.branch_source_id = ANY(:branch_ids)
    GROUP BY 1, 2, 3, 4
"""

# What was sold at each branch, at cost, to put losses in proportion
COGS_SQL = f"""
    SELECT s.branch_source_id AS branch_id, SUM(i.quantity * i.unit_cost) AS cost
    FROM raw.sale_items i
    JOIN raw.sales s ON s.source_id = i.sale_source_id
    WHERE {IN_PERIOD} AND s.branch_source_id = ANY(:branch_ids)
    GROUP BY 1
"""

PRODUCTS_SQL = """
    SELECT p.source_id AS id, p.product_name AS product, c.category_name AS category
    FROM raw.products p
    JOIN raw.product_categories c ON c.source_id = p.category_source_id
"""

# ===========================================================================
# Fetch and shape the numbers (every branch first, for the branch chart)
# ===========================================================================
branch_names = dict(zip(f.branches["source_id"], f.branches["short"]))
adj = ask(ADJUST_SQL, branch_ids=f.all_ids)
cogs = ask(COGS_SQL, branch_ids=f.all_ids)
adj["branch"] = adj["branch_id"].map(branch_names)
cogs["branch"] = cogs["branch_id"].map(branch_names)
if f.has_previous:
    adj_before = ask(ADJUST_SQL, f.prev_start, f.prev_end, branch_ids=f.branch_ids)
    cogs_before = ask(COGS_SQL, f.prev_start, f.prev_end, branch_ids=f.branch_ids)
else:
    adj_before = cogs_before = None

per_branch = (
    adj.groupby("branch").agg(lost=("lost", "sum"), found=("found", "sum")).reset_index()
    .merge(cogs[["branch", "cost"]], on="branch", how="left")
)
per_branch["rate"] = per_branch["lost"] / per_branch["cost"]

here = adj[adj["branch_id"].isin(f.branch_ids)].merge(ask(PRODUCTS_SQL), on="id", how="left")
if here.empty:
    st.info("No stock counts in this period. Counts happen once a month; pick a longer period.")
    st.stop()

lost, found = here["lost"].sum(), here["found"].sum()
net = found - lost
cost = cogs.loc[cogs["branch_id"].isin(f.branch_ids), "cost"].sum()
rate = lost / cost if cost else 0
counts_done = here.groupby("branch")["count_id"].nunique()

# Each product at each branch: how often it came up short at a count
items = (
    here.assign(short=here["lost"] > here["found"])
    .groupby(["branch", "product", "category"])
    .agg(lost=("lost", "sum"), found=("found", "sum"), units_lost=("units_lost", "sum"), short=("short", "sum"))
    .reset_index()
)
items["counts"] = items["branch"].map(counts_done)
items["net"] = items["found"] - items["lost"]
# "keeps going missing": short at three quarters of the counts or more (and at least 3 counts)
repeat = items[(items["counts"] >= 3) & (items["short"] >= 0.75 * items["counts"])].sort_values("lost", ascending=False)

# ===========================================================================
# 1. The brief
# ===========================================================================
head = f"You lost {ui.hl(kes_compact(lost))} of stock {f.period_phrase}, {ui.hl(f'{rate:.1%}')} of what you sold at cost."
parts = [
    f"Stock counts also found <strong>{kes_compact(found)}</strong> more than the records showed, so the net loss is "
    f"<strong>{kes_compact(-net)}</strong>. Gains that large point to record-keeping mistakes as well as missing stock."
    if net < 0
    else f"Counts found <strong>{kes_compact(found)}</strong> more than the records showed, more than was lost."
]
if f.branch == ALL and len(per_branch) > 1:
    worst = per_branch.loc[per_branch["rate"].idxmax()]
    others = per_branch.loc[per_branch["branch"] != worst["branch"], "rate"].median()
    if others and worst["rate"] > 1.5 * others:
        parts.append(
            f"<strong>{esc(worst['branch'])}</strong> loses the most: {worst['rate']:.1%} of its sales at cost, "
            f"about {worst['rate'] / others:.1f} times the other branches."
        )
if len(repeat):
    r = repeat.iloc[0]
    every = "every count" if r["short"] == r["counts"] else f"{int(r['short'])} of {int(r['counts'])} counts"
    parts.append(
        f"{esc(r['product'])} at {esc(r['branch'])} came up short at <strong>{every}</strong>, "
        f"{kes_compact(r['lost'])} in all."
    )
st.html(ui.brief(head, " ".join(parts)))

# ===========================================================================
# 2. Headline numbers (for losses, going up is bad, so the colours are reversed)
# ===========================================================================


def worse_if_up(change, text, flat=0.005):
    if change is None:
        return {}
    way = "flat" if abs(change) < flat else ("down" if change > 0 else "up")
    return {"delta": text, "way": way, "arrow": "↑" if change > 0 else "↓"}


lost_before = adj_before["lost"].sum() if adj_before is not None else None
found_before = adj_before["found"].sum() if adj_before is not None else None
rate_before = lost_before / cogs_before["cost"].sum() if adj_before is not None and cogs_before["cost"].sum() else None
lost_change = pct_change(lost, lost_before) if lost_before else None
net_change = pct_change(-net, lost_before - found_before) if lost_before and lost_before > found_before else None
st.html(
    ui.kpi_strip(
        [
            {
                "label": "Stock lost",
                "value": kes_compact(lost),
                "sub": f"{here['units_lost'].sum():,.0f} units missing at counts",
                **worse_if_up(lost_change, signed_pct(lost_change) if lost_change is not None else ""),
            },
            {
                "label": "Found at counts",
                "value": kes_compact(found),
                "sub": "more than the records showed",
            },
            {
                "label": "Net loss",
                "value": kes_compact(max(-net, 0)),
                "sub": "lost minus found" if net < 0 else "counts found more than was lost",
                **worse_if_up(net_change, signed_pct(net_change) if net_change is not None else ""),
            },
            {
                "label": "Loss rate",
                "value": f"{rate:.1%}",
                "sub": "of sales, at cost",
                **worse_if_up(
                    (rate - rate_before) if rate_before is not None else None,
                    signed_points((rate - rate_before) * 100) if rate_before is not None else "",
                    flat=0.0005,
                ),
            },
        ],
        compare_label=f.compare_label,
        spark_colour=t["violet"],
    )
)

# ===========================================================================
# 3. Each stock count: found vs lost
# ===========================================================================
with st.container(key="k_card_counts"):
    by_count = (
        here.groupby("counted_on").agg(lost=("lost", "sum"), found=("found", "sum"), branches=("branch", "nunique"))
        .reset_index()
        .sort_values("counted_on")
    )
    by_count["label"] = pd.to_datetime(by_count["counted_on"]).map(short_date)
    by_count["net"] = by_count["found"] - by_count["lost"]
    by_count["net_text"] = by_count["net"].map(lambda v: f"net {'−' if v < 0 else '+'}{kes_compact(abs(v)).replace('KES ', '')}")
    by_count["lost_text"] = by_count["lost"].map(kes_compact)
    by_count["found_text"] = by_count["found"].map(kes_compact)
    trend_note = ""
    if len(by_count) >= 3:
        first, last = by_count["net"].iloc[0], by_count["net"].iloc[-1]
        if first < 0 and last < 0 and abs(last) < 0.6 * abs(first):
            trend_note = (
                f" The net loss has been shrinking: from {kes_compact(-first)} at the {by_count['label'].iloc[0]} count "
                f"to {kes_compact(-last)} at the latest one."
            )
        elif first < 0 and last < 0 and abs(last) > 1.4 * abs(first):
            trend_note = f" The net loss is growing: {kes_compact(-first)} at the first count, {kes_compact(-last)} at the latest."
    st.html(
        ui.card_head(
            "What each stock count found",
            "Every branch is counted about once a month. Above the line: stock found that the records didn't show. "
            "Below it: stock missing. The black tick is the net result." + trend_note,
            ui.legend([("Found", t["violet"], "bar"), ("Missing", t["down"], "bar"), ("Net", t["ink"], "tick")]),
        )
    )
    st.altair_chart(
        charts.gain_loss_columns(
            by_count,
            x="label",
            x_order=by_count["label"].tolist(),
            tooltip=[
                alt.Tooltip("label:N", title="Count on"),
                alt.Tooltip("lost_text:N", title="Missing"),
                alt.Tooltip("found_text:N", title="Found"),
                alt.Tooltip("net_text:N", title="Result"),
                alt.Tooltip("branches:Q", title="Branches counted"),
            ],
        ),
        theme=None,
        width="stretch",
    )

# ===========================================================================
# 4. Keeps going missing + branches
# ===========================================================================
left, right = st.columns([1.3, 1], gap="medium")

with left, st.container(key="k_card_repeat"):
    if len(repeat):
        rows = [
            {
                "name": r["product"],
                "tag": r["branch"],
                "meta": f"Short at {int(r['short'])} of {int(r['counts'])} counts · {r['units_lost']:,.0f} units missing"
                + (" · never over" if r["found"] == 0 else ""),
                "value": kes_compact(r["lost"]),
                "note": "lost",
            }
            for _, r in repeat.head(6).iterrows()
        ]
        more = f'<div class="k-more">And {len(repeat) - 6} more in the table below.</div>' if len(repeat) > 6 else ""
        st.html(
            ui.card_head(
                "Keeps going missing",
                "Items that come up short count after count. A pattern like this points to theft or a "
                "process problem (sales not rung up, deliveries not checked) rather than a miscount.",
            )
            + ui.list_rows(rows)
            + more
        )
    else:
        st.html(ui.card_head("Keeps going missing", "No item comes up short at most counts. Losses look random, not a pattern."))


def pick_branch(key):
    picked = st.session_state[key].selection.get("pick") or []
    st.session_state["branch"] = picked[0]["branch"] if picked else ALL


with right, st.container(key="k_card_branches"):
    head_col, button_col = st.columns([3, 1], vertical_alignment="top")
    with head_col:
        st.html(
            ui.card_head(
                "Branches",
                "Stock missing at each branch, and as a share of what it sold at cost. "
                "Click a branch to focus the page on it.",
            )
        )
    with button_col:
        if f.branch != ALL:

            def show_all():
                st.session_state["branch"] = ALL
                reset_branch_chart()

            st.button("Show all", on_click=show_all, icon=":material/close:", type="tertiary")
    per_branch["focus"] = (f.branch == ALL) | (per_branch["branch"] == f.branch)
    per_branch["lost_text"] = per_branch["lost"].map(kes_compact)
    per_branch["rate_text"] = per_branch["rate"].map("{:.1%}".format)
    per_branch["found_text"] = per_branch["found"].map(kes_compact)
    chart_key = f"loss_branch_chart_{st.session_state.get('branch_chart_round', 0)}"
    st.altair_chart(
        charts.bars_with_columns(
            per_branch,
            category="branch",
            value="lost",
            first="lost_text",
            second="rate_text",
            tooltip=[
                alt.Tooltip("branch:N", title="Branch"),
                alt.Tooltip("lost_text:N", title="Missing"),
                alt.Tooltip("found_text:N", title="Found"),
                alt.Tooltip("rate_text:N", title="Share of sales at cost"),
            ],
            pick="branch",
        ),
        theme=None,
        width="stretch",
        key=chart_key,
        on_select=functools.partial(pick_branch, chart_key),
        selection_mode="pick",
    )

# ===========================================================================
# 5. Every item, as a sortable table
# ===========================================================================
with st.container(key="k_card_items"):
    options = {"All": items, "Net loss": items[items["net"] < 0], "Net gain": items[items["net"] > 0]}
    if st.session_state.get("loss_view") not in options:
        st.session_state["loss_view"] = "All"
    head_col, pick_col = st.columns([1.3, 1], vertical_alignment="bottom")
    with pick_col, st.container(horizontal=True, horizontal_alignment="right"):
        choice = st.selectbox(
            "Show",
            list(options),
            key="loss_view",
            format_func=lambda o: f"All items ({len(items)})" if o == "All" else f"{o} ({len(options[o])})",
            label_visibility="collapsed",
            width=240,
        )
    with head_col:
        st.html(ui.card_head("Every item", "Each product at each branch, biggest losses first. Click a column heading to sort."))
    table = options[choice].sort_values("lost", ascending=False)
    table = table.assign(short_text=table["short"].astype(int).astype(str) + " of " + table["counts"].astype(int).astype(str))
    st.dataframe(
        table[["product", "branch", "category", "lost", "found", "net", "short_text", "units_lost"]],
        hide_index=True,
        height=min(440, 38 + 35 * len(table) + 3),
        width="stretch",
        column_config={
            "product": st.column_config.TextColumn("Product", width="medium"),
            "branch": "Branch",
            "category": "Category",
            "lost": st.column_config.NumberColumn("Missing (KES)", format="%,.0f"),
            "found": st.column_config.NumberColumn("Found (KES)", format="%,.0f"),
            "net": st.column_config.NumberColumn("Net (KES)", format="%,.0f"),
            "short_text": "Short at counts",
            "units_lost": st.column_config.NumberColumn("Units missing", format="%,.0f"),
        },
    )

st.html(
    ui.footnote(
        f"From stock counts {f.period_phrase}, valued at cost. 'Missing' is stock the records said was there but "
        f"wasn't; 'found' is stock that was there but not in the records. {client.demo_note()}"
    )
)
