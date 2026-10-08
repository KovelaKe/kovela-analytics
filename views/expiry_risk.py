"""Expiry risk: which stock will expire before it sells, when, and where."""

import functools
from html import escape as esc

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from helpers import charts, client
from helpers import components as ui
from helpers.filters import ALL, page_top, reset_branch_chart
from helpers.format import kes_compact, long_date, short_date
from helpers.sql import make_ask
from helpers.stock_model import BATCH_SQL, PACE_SQL
from helpers.theme import tokens

t = tokens()
conn = st.connection("kovela", type="sql")  # login details come from .streamlit/secrets.toml

f = page_top(conn, "Expiry risk")
ask = make_ask(conn, f)

AT_RISK = "#EC835A"  # status colour for "likely to expire unsold" (always shown with its label)
EXPIRED = "#D03B3B"

# ===========================================================================
# The questions this page asks the database
# ===========================================================================
# BATCH_SQL (every batch on the shelves) and PACE_SQL (units sold per product per branch)
# are shared with the Branch transfers page: see helpers/stock_model.py

# ===========================================================================
# Work out what will sell before it expires
# ===========================================================================
# Days to expiry are counted from the latest day in the data ("today" for this demo).
today = pd.Timestamp(f.last_day)

batches = ask(BATCH_SQL, branch_ids=f.all_ids)
pace = ask(PACE_SQL, branch_ids=f.all_ids)
pace["per_day"] = pace["units"] / f.days
batches = batches.merge(pace[["branch_id", "id", "per_day"]], on=["branch_id", "id"], how="left").fillna({"per_day": 0})
branch_names = dict(zip(f.branches["source_id"], f.branches["short"]))
batches["branch"] = batches["branch_id"].map(branch_names)
batches["expiry_date"] = pd.to_datetime(batches["expiry_date"])
batches["days_left"] = (batches["expiry_date"] - today).dt.days
batches["value"] = batches["qty"] * batches["unit_cost"]

# Pharmacies sell the oldest batch first. So for each product at each branch, a batch only
# gets sold after every batch that expires before it. Whatever can't be sold by its
# expiry date at the current pace is "at risk".
batches = batches.sort_values(["branch_id", "id", "expiry_date"])
ahead = batches.groupby(["branch_id", "id"])["qty"].cumsum() - batches["qty"]  # units to sell first
can_sell = (batches["per_day"] * batches["days_left"].clip(lower=0) - ahead).clip(lower=0)
batches["sells_in_time"] = np.minimum(batches["qty"], can_sell)
batches["risk_units"] = batches["qty"] - batches["sells_in_time"]
batches["risk_value"] = batches["risk_units"] * batches["unit_cost"]
batches["state"] = np.select(
    [batches["days_left"] <= 0, batches["risk_units"] >= 0.5],
    ["Expired", "Won't sell in time"],
    default="Will sell in time",
)

# Where else does each product sell faster? (a hint for moving stock)
fastest = pace.assign(branch=pace["branch_id"].map(branch_names)).sort_values("per_day", ascending=False)


def faster_branch(row):
    others = fastest[(fastest["id"] == row["id"]) & (fastest["branch_id"] != row["branch_id"])]
    if len(others) and others.iloc[0]["per_day"] > max(row["per_day"] * 1.2, 0.05):
        best = others.iloc[0]
        return f"sells faster at {best['branch']} ({best['per_day']:.1f} a day)"
    return ""


per_branch = (
    batches.groupby("branch").agg(value=("value", "sum"), risk=("risk_value", "sum")).reset_index()
)
here = batches[batches["branch_id"].isin(f.branch_ids)].copy()
if here.empty:
    st.info("No stock on the shelves for this branch.")
    st.stop()

total_value = here["value"].sum()
risk_value = here["risk_value"].sum()
soon = here[here["days_left"].between(1, 30)]
within90 = here[here["days_left"].between(1, 90)]
expired = here[here["days_left"] <= 0]

# ===========================================================================
# 1. The brief
# ===========================================================================
head = f"{ui.hl(kes_compact(risk_value))} of stock is likely to expire before it sells."
parts = []
if len(soon):
    parts.append(
        f"<strong>{kes_compact(soon['value'].sum())}</strong> expires in the next 30 days, and "
        f"<strong>{kes_compact(soon['risk_value'].sum())}</strong> of that won't sell in time."
    )
if f.branch == ALL and per_branch["risk"].max() > 0:
    worst_branch = per_branch.loc[per_branch["risk"].idxmax()]
    parts.append(
        f"<strong>{esc(worst_branch['branch'])}</strong> holds the most at risk ({kes_compact(worst_branch['risk'])})."
    )
urgent = here[(here["days_left"] > 0) & (here["risk_units"] >= 0.5)].sort_values("days_left")
if len(urgent):
    u = urgent.iloc[0]
    when = "tomorrow" if u["days_left"] == 1 else f"in {int(u['days_left'])} days"
    parts.append(
        f"Most urgent: {esc(u['product'])} at {esc(u['branch'])}, where "
        f"<strong>{u['risk_units']:,.0f} units</strong> expire {when}."
    )
st.html(ui.brief(head, " ".join(parts)))

# ===========================================================================
# 2. Headline numbers
# ===========================================================================
st.html(
    ui.kpi_strip(
        [
            {
                "label": "Likely to expire unsold",
                "value": kes_compact(risk_value),
                "sub": f"{risk_value / total_value:.0%} of stock value" if total_value else "",
            },
            {
                "label": "Expiring in 30 days",
                "value": kes_compact(soon["value"].sum()),
                "sub": f"{len(soon)} batches · {kes_compact(soon['risk_value'].sum())} won't sell",
            },
            {
                "label": "Expiring in 90 days",
                "value": kes_compact(within90["value"].sum()),
                "sub": f"{len(within90)} batches · {kes_compact(within90['risk_value'].sum())} won't sell",
            },
            {
                "label": "Expired on the shelf",
                "value": kes_compact(expired["value"].sum()),
                "sub": f"{len(expired)} batches to remove" if len(expired) else "nothing past its date",
            },
        ],
        compare_label="",
        spark_colour=t["violet"],
    )
)

# ===========================================================================
# 3. When stock expires, month by month
# ===========================================================================
with st.container(key="k_card_months"):
    horizon = today.to_period("M") + 12  # the next 12 months, then everything later in one column
    here["month"] = here["expiry_date"].dt.to_period("M")
    here["column"] = np.where(
        here["month"] > horizon, "Later", here["expiry_date"].dt.strftime("%b %y")
    )
    order = [p.strftime("%b %y") for p in pd.period_range(today.to_period("M"), horizon, freq="M")] + ["Later"]
    months = (
        here.groupby("column")
        .agg(value=("value", "sum"), risk=("risk_value", "sum"), batches=("batch_number", "count"))
        .reindex(order)
        .fillna(0)
        .reset_index()
    )
    months["safe"] = months["value"] - months["risk"]
    # label only the months where a real amount is at risk
    months["label"] = months["risk"].map(lambda v: kes_compact(v) if v >= 0.04 * max(risk_value, 1) else "")
    months["value_text"] = months["value"].map(kes_compact)
    months["risk_text"] = months["risk"].map(kes_compact)
    long = pd.concat(
        [
            months.assign(part="Will sell in time", value=months["safe"], part_order=0),
            months.assign(part="Likely to expire unsold", value=months["risk"], part_order=1),
        ]
    )
    first_two = months.head(2)["risk"].sum()
    st.html(
        ui.card_head(
            "When stock expires",
            f"Stock value by the month its batch expires. The orange part won't sell in time at the pace of "
            f"sales {f.period_phrase}. The next two months alone hold <strong>{kes_compact(first_two)}</strong> "
            "that's likely to be lost.",
            ui.legend([("Will sell in time", t["violet_soft"], "bar"), ("Likely to expire unsold", AT_RISK, "bar")]),
        )
    )
    st.altair_chart(
        charts.stacked_columns(
            long,
            months.assign(total=months["value"]),
            x="column",
            x_order=order,
            parts=["Will sell in time", "Likely to expire unsold"],
            colours=[t["violet_soft"], AT_RISK],
            tooltip=[
                alt.Tooltip("column:N", title="Expires in"),
                alt.Tooltip("value_text:N", title="Stock value"),
                alt.Tooltip("risk_text:N", title="Likely to expire unsold"),
                alt.Tooltip("batches:Q", title="Batches", format=","),
            ],
            label="label",
            height=280,
        ),
        theme=None,
        width="stretch",
    )

# ===========================================================================
# 4. Act on these first + branches
# ===========================================================================
left, right = st.columns([1.3, 1], gap="medium")

with left, st.container(key="k_card_act"):
    act = here[(here["days_left"] > 0) & (here["risk_units"] >= 0.5)].copy()
    # most money lost soonest first: value at risk, weighted towards batches expiring sooner
    act["priority"] = act["risk_value"] / np.sqrt(act["days_left"].clip(lower=1))
    act = act.sort_values("priority", ascending=False)
    if len(act):
        rows = []
        for _, r in act.head(6).iterrows():
            days = int(r["days_left"])
            hint = faster_branch(r)
            rows.append(
                {
                    "name": r["product"],
                    "tag": r["branch"],
                    "meta": f"Expires {short_date(r['expiry_date'])} ({days} day{'s' if days != 1 else ''})"
                    + (f" · {hint}" if hint else (" · no sales in the period" if r["per_day"] == 0 else "")),
                    "value": kes_compact(r["risk_value"]),
                    "note": f"{r['risk_units']:,.0f} of {r['qty']:,.0f} won't sell",
                }
            )
        st.html(
            ui.card_head(
                "Act on these first",
                "The batches where the most money will be lost soonest. Move them to a branch that sells "
                "them faster, return them to the supplier, or discount them before they expire.",
            )
            + ui.list_rows(rows)
        )
    else:
        st.html(ui.card_head("Act on these first", "Every batch should sell before it expires at the current pace."))


def pick_branch(key):
    picked = st.session_state[key].selection.get("pick") or []
    st.session_state["branch"] = picked[0]["branch"] if picked else ALL


with right, st.container(key="k_card_branches"):
    head_col, button_col = st.columns([3, 1], vertical_alignment="top")
    with head_col:
        st.html(
            ui.card_head(
                "Branches",
                "Stock likely to expire unsold at each branch, and its share of that branch's stock. "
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
    per_branch["risk_text"] = per_branch["risk"].map(kes_compact)
    per_branch["share_text"] = (per_branch["risk"] / per_branch["value"]).map("{:.0%}".format)
    chart_key = f"expiry_branch_chart_{st.session_state.get('branch_chart_round', 0)}"
    st.altair_chart(
        charts.bars_with_columns(
            per_branch,
            category="branch",
            value="risk",
            first="risk_text",
            second="share_text",
            tooltip=[
                alt.Tooltip("branch:N", title="Branch"),
                alt.Tooltip("risk_text:N", title="Likely to expire unsold"),
                alt.Tooltip("share_text:N", title="Share of branch stock"),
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
# 5. Every batch, as a sortable table
# ===========================================================================
with st.container(key="k_card_batches"):
    states = [s for s in ["Expired", "Won't sell in time", "Will sell in time"] if (here["state"] == s).any()]
    counts = here["state"].value_counts()
    if st.session_state.get("expiry_state") not in ["All", *states]:
        st.session_state["expiry_state"] = "All"
    head_col, pick_col = st.columns([1.3, 1], vertical_alignment="bottom")
    with pick_col, st.container(horizontal=True, horizontal_alignment="right"):
        choice = st.selectbox(
            "Show",
            ["All", *states],
            key="expiry_state",
            format_func=lambda s: f"All batches ({len(here)})" if s == "All" else f"{s} ({counts[s]})",
            label_visibility="collapsed",
            width=260,
        )
    with head_col:
        st.html(ui.card_head("Every batch", "Each batch on the shelves, soonest to expire first. Click a column heading to sort."))
    table = here if choice == "All" else here[here["state"] == choice]
    table = table.sort_values("expiry_date").assign(expires=table["expiry_date"].dt.date)
    st.dataframe(
        # what matters most first; the long batch number last
        table[["product", "branch", "expires", "days_left", "state", "risk_value", "qty", "per_day", "batch_number"]],
        hide_index=True,
        height=min(440, 38 + 35 * len(table) + 3),
        width="stretch",
        column_config={
            "product": st.column_config.TextColumn("Product", width="medium"),
            "branch": "Branch",
            "batch_number": "Batch",
            "expires": st.column_config.DateColumn("Expires", format="D MMM YYYY"),
            "days_left": st.column_config.NumberColumn("Days left", format="%d"),
            "qty": st.column_config.NumberColumn("In stock", format="%,.0f"),
            "per_day": st.column_config.NumberColumn("Sells a day", format="%.1f"),
            "state": "Outlook",
            "risk_value": st.column_config.NumberColumn("At risk (KES)", format="%,.0f"),
        },
    )

st.html(
    ui.footnote(
        f"Days to expiry are counted from {long_date(f.last_day)}, the latest day in the data. A batch is at risk "
        f"when, selling the oldest batch first at the pace of sales {f.period_phrase}, it can't all be sold before "
        f"its expiry date. Values are at cost. {client.demo_note()}"
    )
)
