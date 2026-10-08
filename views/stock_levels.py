"""Stock levels: how much stock is on the shelves, how long it will last, and what needs attention."""

import datetime as dt
import functools
from html import escape as esc

import altair as alt
import pandas as pd
import streamlit as st

from helpers import charts, client
from helpers import components as ui
from helpers.filters import ALL, page_top, reset_branch_chart
from helpers.format import kes, kes_compact, long_date, pct_change, short_date, signed_pct
from helpers.sql import WHERE, make_ask
from helpers.theme import tokens

t = tokens()
conn = st.connection("kovela", type="sql")  # login details come from .streamlit/secrets.toml

f = page_top(conn, "Stock levels")
ask = make_ask(conn, f)

LOW, HIGH, VERY_HIGH = client.STOCK_LOW_DAYS, client.STOCK_HIGH_DAYS, client.STOCK_VERY_HIGH_DAYS

# Each state of stock, worst first. Status colours always come with a written label.
STATES = {
    "Out of stock": "#D03B3B",
    "Running low": "#FAB219",
    "Healthy": "#0CA30C",
    "Overstocked": "#EC835A",
    "Heavily overstocked": "#B4532A",
    "Not selling": "#8A8396",
}
STATE_HELP = {
    "Out of stock": "none left, but it sells",
    "Running low": f"under {LOW} days left",
    "Healthy": f"{LOW}–{HIGH} days left",
    "Overstocked": f"{HIGH}–{VERY_HIGH} days left",
    "Heavily overstocked": f"over {VERY_HIGH} days left",
    "Not selling": "no sales in the period",
}

# ===========================================================================
# The questions this page asks the database
# ===========================================================================
# What's on the shelves now, per branch and product, valued at what it cost to buy
STOCK_SQL = """
    SELECT ib.branch_source_id                                                     AS branch_id,
           ib.product_source_id                                                    AS id,
           SUM(ib.quantity_on_hand)                                                AS qty,
           SUM(ib.quantity_on_hand * COALESCE(b.unit_cost, p.current_purchase_price)) AS value,
           MAX(ib.last_movement_at AT TIME ZONE 'UTC')                             AS last_movement
    FROM raw.inventory_balances ib
    JOIN raw.products p ON p.source_id = ib.product_source_id
    LEFT JOIN raw.batches b ON b.source_id = ib.batch_source_id
    WHERE ib.branch_source_id = ANY(:branch_ids)
    GROUP BY 1, 2
"""

# How fast each product sells at each branch in the chosen period
PACE_SQL = f"""
    SELECT i.branch_source_id             AS branch_id,
           i.product_source_id            AS id,
           SUM(i.quantity)                AS units,
           SUM(i.quantity * i.unit_cost)  AS cost
    FROM raw.sale_items i
    JOIN raw.sales s ON s.source_id = i.sale_source_id
    WHERE {WHERE}
    GROUP BY 1, 2
"""

PRODUCTS_SQL = """
    SELECT p.source_id AS id, p.product_name AS product, c.category_name AS category
    FROM raw.products p
    JOIN raw.product_categories c ON c.source_id = p.category_source_id
"""

# Stock value at the end of every week: all movements in and out, added up over time
TREND_SQL = """
    WITH weekly AS (
        SELECT date_trunc('week', m.movement_at AT TIME ZONE 'UTC')::date                         AS week,
               MAX((m.movement_at AT TIME ZONE 'UTC')::date)                                      AS last_day,
               SUM(m.quantity * m.unit_cost)                                                      AS change,
               COALESCE(SUM(m.quantity * m.unit_cost) FILTER (WHERE m.movement_type = 'PURCHASE_RECEIPT'), 0) AS received,
               COALESCE(-SUM(m.quantity * m.unit_cost) FILTER (WHERE m.movement_type = 'SALE'), 0)            AS sold
        FROM raw.inventory_movements m
        WHERE m.branch_source_id = ANY(:branch_ids)
          AND (m.movement_at AT TIME ZONE 'UTC')::date <= :end
        GROUP BY 1
    )
    SELECT week, last_day, SUM(change) OVER (ORDER BY week) AS stock_value, received, sold
    FROM weekly
    ORDER BY week
"""

# Stock value on a given day, and what came in / went out between two days
FLOW_SQL = """
    SELECT COALESCE(SUM(m.quantity * m.unit_cost) FILTER (WHERE (m.movement_at AT TIME ZONE 'UTC')::date < :start), 0) AS opening,
           COALESCE(SUM(m.quantity * m.unit_cost) FILTER (
               WHERE m.movement_type = 'PURCHASE_RECEIPT'
                 AND (m.movement_at AT TIME ZONE 'UTC')::date BETWEEN :start AND :end), 0)                         AS received,
           COALESCE(-SUM(m.quantity * m.unit_cost) FILTER (
               WHERE m.movement_type = 'SALE'
                 AND (m.movement_at AT TIME ZONE 'UTC')::date BETWEEN :start AND :end), 0)                         AS sold
    FROM raw.inventory_movements m
    WHERE m.branch_source_id = ANY(:branch_ids)
"""

# ===========================================================================
# Fetch and shape the numbers (every branch first, for the branch chart)
# ===========================================================================
stock = ask(STOCK_SQL, branch_ids=f.all_ids)
pace = ask(PACE_SQL, branch_ids=f.all_ids)
names = ask(PRODUCTS_SQL)

lines = stock.merge(pace, on=["branch_id", "id"], how="outer").fillna({"qty": 0, "value": 0, "units": 0, "cost": 0})
lines = lines.merge(names, on="id", how="left")
branch_names = dict(zip(f.branches["source_id"], f.branches["short"]))
lines["branch"] = lines["branch_id"].map(branch_names)
lines["per_day"] = lines["units"] / f.days
lines["days_left"] = lines["qty"] / lines["per_day"].where(lines["per_day"] > 0)


def state(row):
    if row["units"] == 0:
        return "Not selling" if row["qty"] > 0 else None
    if row["qty"] <= 0:
        return "Out of stock"
    if row["days_left"] < LOW:
        return "Running low"
    if row["days_left"] <= HIGH:
        return "Healthy"
    if row["days_left"] <= VERY_HIGH:
        return "Overstocked"
    return "Heavily overstocked"


lines["state"] = lines.apply(state, axis=1)
lines = lines[lines["state"].notna()]

# Each branch: stock value and how many days it would last at the current pace
per_branch = lines.groupby("branch").agg(value=("value", "sum"), cost=("cost", "sum")).reset_index()
per_branch["days"] = per_branch["value"] / (per_branch["cost"] / f.days)

# From here on, only the branch picked at the top
here = lines[lines["branch_id"].isin(f.branch_ids)]
total_value = here["value"].sum()
daily_cost = here["cost"].sum() / f.days
cover_days = total_value / daily_cost if daily_cost else float("nan")
flow = ask(FLOW_SQL).iloc[0]
opening = flow["opening"]

by_state = here.groupby("state").agg(value=("value", "sum"), items=("id", "count")).reindex(STATES).fillna(0)
over = here[here["state"].isin(["Overstocked", "Heavily overstocked", "Not selling"])]
over_value = over["value"].sum()
heavy_value = here.loc[here["state"].isin(["Heavily overstocked", "Not selling"]), "value"].sum()
low = here[here["state"].isin(["Out of stock", "Running low"])].sort_values("days_left")
n_out = int((here["state"] == "Out of stock").sum())


def as_time(days):
    """180 -> 'about 6 months', 45 -> '45 days'."""
    if days >= 60:
        return f"about {days / 30.4:.0f} months"
    return f"{days:.0f} days"


# ===========================================================================
# 1. The brief
# ===========================================================================
head = f"You're holding {ui.hl(kes_compact(total_value))} of stock, {ui.hl(as_time(cover_days))} of sales."
parts = []
if total_value:
    parts.append(
        f"<strong>{kes_compact(heavy_value)}</strong> of it ({heavy_value / total_value:.0%}) is more than "
        f"{VERY_HIGH} days' supply or isn't selling: money sitting on the shelves."
    )
move = pct_change(total_value, opening) if opening > 0 else None
if move is not None and move < -0.02:
    parts.append(
        f"Stock has fallen from {kes_compact(opening)} on {short_date(f.start)}: you bought "
        f"<strong>{kes_compact(flow['received'])}</strong> but sold <strong>{kes_compact(flow['sold'])}</strong> at cost."
    )
elif move is not None and move > 0.02:
    parts.append(
        f"Stock has grown from {kes_compact(opening)} on {short_date(f.start)}: you bought "
        f"<strong>{kes_compact(flow['received'])}</strong> and sold <strong>{kes_compact(flow['sold'])}</strong> at cost."
    )
if n_out:
    first = low[low["state"] == "Out of stock"].iloc[0]
    where = f" ({esc(first['product'])} at {esc(first['branch'])})" if n_out == 1 else ""
    parts.append(f"<strong>{n_out}</strong> item{'s are' if n_out > 1 else ' is'} out of stock{where}.")
n_low = len(low) - n_out
if n_low:
    parts.append(f"<strong>{n_low}</strong> more {'are' if n_low > 1 else 'is'} running low.")
elif not n_out:
    parts.append("Nothing is running low.")
st.html(ui.brief(head, " ".join(parts)))

# ===========================================================================
# 2. Headline numbers
# ===========================================================================
st.html(
    ui.kpi_strip(
        [
            {
                "label": "Stock value",
                "value": kes_compact(total_value),
                "sub": f"at cost · {here['id'].nunique()} products",
                # neutral: more stock isn't automatically good or bad
                **(
                    {"delta": f"{signed_pct(move)} since {short_date(f.start)}", "way": "flat",
                     "arrow": "↑" if move > 0 else "↓"}
                    if move is not None
                    else {}
                ),
            },
            {
                "label": "Days of stock",
                "value": f"{cover_days:.0f}",
                "sub": f"healthy is {LOW}–{HIGH} days",
            },
            {
                "label": "Running low",
                "value": f"{len(low)}",
                "sub": f"{n_out} out of stock" if n_out else "none out of stock",
            },
            {
                "label": f"Over {HIGH} days' stock",
                "value": kes_compact(over_value),
                "sub": f"{over_value / total_value:.0%} of value · {kes_compact(heavy_value)} over {VERY_HIGH} days"
                if total_value
                else "",
            },
        ],
        compare_label=f"stock on {short_date(f.start)}",
        spark_colour=t["violet"],
    )
)

# ===========================================================================
# 3. Stock health + stock value over time
# ===========================================================================
left, right = st.columns([1.1, 1.2], gap="medium")

with left, st.container(key="k_card_health"):
    rows = [
        {
            "name": name,
            "help": STATE_HELP[name],
            "colour": colour,
            "share": by_state.loc[name, "value"] / total_value if total_value else 0,
            "value": kes_compact(by_state.loc[name, "value"]),
            "count": f"{int(by_state.loc[name, 'items'])} item{'' if by_state.loc[name, 'items'] == 1 else 's'}",
        }
        for name, colour in STATES.items()
    ]
    st.html(
        ui.card_head(
            "Stock health",
            f"Stock value by how long it will last at the pace of sales {f.period_phrase}. "
            "An item is one product at one branch.",
        )
        + ui.status_strip(rows)
    )

with right, st.container(key="k_card_trend"):
    # up to the end date; when that's the latest day, include everything since (stock is "now")
    trend = ask(TREND_SQL, end=dt.date(9999, 12, 31) if f.end == f.last_day else f.end)
    # each point is the stock value on the last day anything moved that week
    trend["period"] = pd.to_datetime(trend["last_day"])
    trend = trend[trend["period"] >= pd.Timestamp(f.start)]
    st.html(
        ui.card_head(
            "Stock value over time",
            "What the stock on the shelves was worth at cost at the end of each week. "
            "It rises when deliveries arrive and falls as you sell.",
        )
    )
    if len(trend) >= 2:
        long = trend.assign(series="This period", value=trend["stock_value"])[["period", "series", "value"]]
        wide = trend.assign(
            when=trend["period"].dt.strftime("%a %d %b"),
            value_text=trend["stock_value"].map(kes_compact),
            received_text=trend["received"].map(kes_compact),
            sold_text=trend["sold"].map(kes_compact),
        )
        st.altair_chart(
            charts.comparison_line(
                long,
                wide,
                y_format="~s",
                x_format="%d %b",
                tooltip=[
                    alt.Tooltip("when:N", title="Value on"),
                    alt.Tooltip("value_text:N", title="Stock value"),
                    alt.Tooltip("received_text:N", title="Delivered that week"),
                    alt.Tooltip("sold_text:N", title="Sold that week (at cost)"),
                ],
                end_label=kes_compact(trend["stock_value"].iloc[-1]),
                height=330,
                x_ticks=5,
            ),
            theme=None,
            width="stretch",
        )
    else:
        st.html(ui.footnote("Pick a longer period to see how stock has moved."))

# ===========================================================================
# 4. What needs attention: running low, and the biggest overstock
# ===========================================================================
left, right = st.columns(2, gap="medium")

with left, st.container(key="k_card_low"):
    if len(low):
        rows = [
            {
                "name": r["product"],
                "tag": r["branch"],
                "meta": f"{r['state']} · sells {r['per_day']:.1f} a day",
                "value": "none left" if r["state"] == "Out of stock" else f"{r['days_left']:.0f} days left",
                "note": f"{r['qty']:,.0f} in stock",
            }
            for _, r in low.head(6).iterrows()
        ]
        more = f'<div class="k-more">And {len(low) - 6} more in the table below.</div>' if len(low) > 6 else ""
        st.html(
            ui.card_head("Running low", f"Items with under {LOW} days of stock left, most urgent first. Reorder these.")
            + ui.list_rows(rows)
            + more
        )
    else:
        st.html(ui.card_head("Running low", f"Nothing has under {LOW} days of stock left."))

with right, st.container(key="k_card_heavy"):
    top_heavy = over.sort_values("value", ascending=False)
    if len(top_heavy):
        rows = [
            {
                "name": r["product"],
                "tag": r["branch"],
                "meta": "no sales in the period"
                if r["state"] == "Not selling"
                else f"{as_time(r['days_left'])} of stock · sells {r['per_day']:.1f} a day",
                "value": kes_compact(r["value"]),
                "note": "at cost",
            }
            for _, r in top_heavy.head(6).iterrows()
        ]
        st.html(
            ui.card_head(
                "Most overstocked",
                f"The biggest amounts of money tied up in stock that will last over {HIGH} days, or isn't selling. "
                "Hold off reordering these, or move them to a branch that sells more.",
            )
            + ui.list_rows(rows)
        )
    else:
        st.html(ui.card_head("Most overstocked", f"Nothing has more than {HIGH} days of stock."))

# ===========================================================================
# 5. Branches (click to focus the page)
# ===========================================================================


def pick_branch(key):
    picked = st.session_state[key].selection.get("pick") or []
    st.session_state["branch"] = picked[0]["branch"] if picked else ALL


with st.container(key="k_card_branches"):
    head_col, button_col = st.columns([4, 1], vertical_alignment="top")
    with head_col:
        st.html(
            ui.card_head(
                "Branches",
                "Stock value at each branch and how many days it would last. Click a branch to focus the page on it.",
            )
        )
    with button_col:
        if f.branch != ALL:

            def show_all():
                st.session_state["branch"] = ALL
                reset_branch_chart()

            st.button("Show all", on_click=show_all, icon=":material/close:", type="tertiary")
    per_branch["focus"] = (f.branch == ALL) | (per_branch["branch"] == f.branch)
    per_branch["value_text"] = per_branch["value"].map(kes_compact)
    per_branch["days_text"] = per_branch["days"].map(lambda d: f"{d:.0f} days")
    chart_key = f"stock_branch_chart_{st.session_state.get('branch_chart_round', 0)}"
    st.altair_chart(
        charts.bars_with_columns(
            per_branch,
            category="branch",
            value="value",
            first="value_text",
            second="days_text",
            tooltip=[
                alt.Tooltip("branch:N", title="Branch"),
                alt.Tooltip("value_text:N", title="Stock value"),
                alt.Tooltip("days_text:N", title="Would last"),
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
# 6. Every item, as a sortable table
# ===========================================================================
with st.container(key="k_card_items"):
    present = [s for s in STATES if (here["state"] == s).any()]
    head_col, pick_col = st.columns([1.3, 1], vertical_alignment="bottom")
    counts = here["state"].value_counts()
    if st.session_state.get("stock_state") not in ["All", *present]:
        st.session_state["stock_state"] = "All"  # e.g. after switching to a branch without that state
    with pick_col, st.container(horizontal=True, horizontal_alignment="right"):
        choice = st.selectbox(
            "Show",
            ["All", *present],
            key="stock_state",
            format_func=lambda s: f"All items ({len(here)})" if s == "All" else f"{s} ({counts[s]})",
            label_visibility="collapsed",
            width=260,
        )
    with head_col:
        st.html(
            ui.card_head(
                "Every item",
                "Each product at each branch, most urgent first. Click a column heading to sort.",
            )
        )
    order = {name: i for i, name in enumerate(STATES)}
    table = here if choice == "All" else here[here["state"] == choice]
    table = table.assign(rank=table["state"].map(order)).sort_values(["rank", "days_left"])
    table = table.assign(last_moved=pd.to_datetime(table["last_movement"]).dt.date)
    st.dataframe(
        table[["product", "branch", "state", "qty", "value", "per_day", "days_left", "last_moved"]],
        hide_index=True,
        height=min(440, 38 + 35 * len(table) + 3),
        width="stretch",
        column_config={
            "product": st.column_config.TextColumn("Product", width="medium"),
            "branch": "Branch",
            "state": "State",
            "qty": st.column_config.NumberColumn("In stock", format="%,.0f"),
            "value": st.column_config.NumberColumn("Value at cost (KES)", format="%,.0f"),
            "per_day": st.column_config.NumberColumn("Sells a day", format="%.1f"),
            "days_left": st.column_config.NumberColumn("Days left", format="%,.0f"),
            "last_moved": st.column_config.DateColumn("Last movement", format="D MMM YYYY"),
        },
    )

st.html(
    ui.footnote(
        f"Stock is what's on the shelves now, valued at what it cost to buy. Days left use the pace of sales "
        f"{f.period_phrase}. Healthy stock ({LOW}–{HIGH} days) is set in client.toml. {client.demo_note()}"
    )
)
