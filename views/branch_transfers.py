"""Branch transfers: what moves between branches, how reliably, and what should move."""

from html import escape as esc

import altair as alt
import pandas as pd
import streamlit as st

from helpers import charts, client
from helpers import components as ui
from helpers.filters import page_top
from helpers.format import kes_compact, long_date, pct_change, short_date, signed_pct
from helpers.sql import make_ask
from helpers.stock_model import BATCH_SQL, PACE_SQL, suggest_transfers
from helpers.theme import tokens

t = tokens()
conn = st.connection("kovela", type="sql")  # login details come from .streamlit/secrets.toml

f = page_top(conn, "Branch transfers")
ask = make_ask(conn, f)

# ===========================================================================
# The questions this page asks the database
# ===========================================================================
# Every transfer line in the period that involves the chosen branch (sending or receiving)
TRANSFER_SQL = """
    SELECT t.transfer_number,
           t.from_branch_source_id                 AS from_id,
           t.to_branch_source_id                   AS to_id,
           t.requested_at  AT TIME ZONE 'UTC'      AS requested,
           t.dispatched_at AT TIME ZONE 'UTC'      AS dispatched,
           t.received_at   AT TIME ZONE 'UTC'      AS received,
           t.transfer_status                       AS status,
           p.product_name                          AS product,
           ti.dispatched_quantity                  AS sent,
           ti.received_quantity                    AS arrived,
           ti.unit_cost
    FROM raw.transfers t
    JOIN raw.transfer_items ti ON ti.transfer_source_id = t.source_id
    JOIN raw.products p ON p.source_id = ti.product_source_id
    WHERE (t.requested_at AT TIME ZONE 'UTC')::date BETWEEN :start AND :end
      AND (t.from_branch_source_id = ANY(:branch_ids) OR t.to_branch_source_id = ANY(:branch_ids))
"""


def hours_text(h):
    """30 -> '30 hours', 64 -> '2.7 days'."""
    if pd.isna(h):
        return "–"
    return f"{h:.0f} hours" if h < 36 else f"{h / 24:.1f} days"


# ===========================================================================
# Transfers made
# ===========================================================================
names = dict(zip(f.branches["source_id"], f.branches["short"]))
order = f.branches["short"].tolist()


def shape(frame):
    frame = frame.copy()
    frame["from_branch"] = frame["from_id"].map(names)
    frame["to_branch"] = frame["to_id"].map(names)
    frame["route"] = frame["from_branch"] + " → " + frame["to_branch"]
    frame["value"] = frame["arrived"].fillna(0) * frame["unit_cost"]
    frame["status"] = frame["status"].str.title()  # RECEIVED -> Received
    for col in ["requested", "dispatched", "received"]:
        frame[col] = pd.to_datetime(frame[col])
    frame["to_dispatch"] = (frame["dispatched"] - frame["requested"]).dt.total_seconds() / 3600
    frame["in_transit"] = (frame["received"] - frame["dispatched"]).dt.total_seconds() / 3600
    frame["total_hours"] = (frame["received"] - frame["requested"]).dt.total_seconds() / 3600
    return frame


made = shape(ask(TRANSFER_SQL))
made_before = shape(ask(TRANSFER_SQL, f.prev_start, f.prev_end)) if f.has_previous else None
n_made = made["transfer_number"].nunique()
sent, arrived = made["sent"].sum(), made["arrived"].sum()

# ===========================================================================
# Transfers that would save stock from expiring
# ===========================================================================
today = pd.Timestamp(f.last_day)  # "today" for this demo: the latest day in the data


@st.cache_data(ttl=600, show_spinner="Working out which transfers would save stock…")
def suggestions(batches, pace, branches, transit, min_saving):
    return suggest_transfers(batches, pace, branches, transit_days=transit, min_saving=min_saving)


batches = ask(BATCH_SQL, branch_ids=f.all_ids)
batches["days_left"] = (pd.to_datetime(batches["expiry_date"]) - today).dt.days
pace = ask(PACE_SQL, branch_ids=f.all_ids)
pace["per_day"] = pace["units"] / f.days
ideas = suggestions(batches, pace, tuple(f.all_ids), client.TRANSIT_DAYS, client.MIN_TRANSFER_SAVING)
ideas = ideas[ideas["from_id"].isin(f.branch_ids) | ideas["to_id"].isin(f.branch_ids)].copy()
ideas["from_branch"] = ideas["from_id"].map(names)
ideas["to_branch"] = ideas["to_id"].map(names)
ideas["expires"] = (today + pd.to_timedelta(ideas["days_left"], unit="D")).dt.date
saving = ideas["saves"].sum()

# ===========================================================================
# 1. The brief
# ===========================================================================
if len(ideas):
    head = f"Moving stock between branches could save {ui.hl(kes_compact(saving))} from expiring."
else:
    head = "No transfer between branches would save stock from expiring right now."
parts = []
if n_made:
    complete = "every one arrived complete" if arrived >= sent else f"{arrived / sent:.0%} of the units arrived"
    parts.append(
        f"<strong>{n_made}</strong> transfer{'s were' if n_made > 1 else ' was'} made {f.period_phrase}, worth "
        f"{kes_compact(made['value'].sum())}, and {complete}, in about {hours_text(made['total_hours'].mean())}."
    )
    routes = made["route"].nunique()
    weeks = max(f.days / 7, 1)
    if n_made >= 6 and routes <= 6 and made.groupby("route")["transfer_number"].nunique().min() >= 2:
        per_week = round(n_made / weeks)
        rate = {1: "one", 2: "two", 3: "three"}.get(per_week, str(per_week))
        parts.append(
            f"They keep to the same {routes} routes, about {rate} a week, rather than following "
            "where stock is needed."
        )
else:
    parts.append(f"No transfers were made {f.period_phrase}.")
if len(ideas):
    top = ideas.iloc[0]
    parts.append(
        f"The biggest suggestion: send <strong>{top['units']:,.0f} {esc(top['product'])}</strong> from "
        f"{esc(top['from_branch'])} to {esc(top['to_branch'])}, saving {kes_compact(top['saves'])}."
    )
st.html(ui.brief(head, " ".join(parts)))

# ===========================================================================
# 2. Headline numbers
# ===========================================================================
n_before = made_before["transfer_number"].nunique() if made_before is not None else 0
st.html(
    ui.kpi_strip(
        [
            {
                "label": "Transfers made",
                "value": f"{n_made}",
                "sub": f"{made['route'].nunique()} routes · {arrived:,.0f} units",
                # neutral: more or fewer transfers isn't good or bad in itself
                **(
                    {"delta": signed_pct(pct_change(n_made, n_before)), "way": "flat",
                     "arrow": "↑" if n_made > n_before else ("↓" if n_made < n_before else "→")}
                    if n_before
                    else {}
                ),
            },
            {
                "label": "Value moved",
                "value": kes_compact(made["value"].sum()),
                "sub": "at cost",
            },
            {
                "label": "Arrived complete",
                "value": f"{arrived / sent:.0%}" if sent else "–",
                "sub": f"{arrived:,.0f} of {sent:,.0f} units sent" if sent else "nothing sent",
            },
            {
                "label": "Time to arrive",
                "value": hours_text(made["total_hours"].mean()) if n_made else "–",
                "sub": f"slowest {hours_text(made['total_hours'].max())}" if n_made else "",
            },
        ],
        compare_label=f.compare_label,
        spark_colour=t["violet"],
    )
)

# ===========================================================================
# 3. Suggested transfers + how long transfers take
# ===========================================================================
left, right = st.columns([1.3, 1], gap="medium")

with left, st.container(key="k_card_ideas"):
    if len(ideas):
        rows = [
            {
                "name": r["product"],
                "tag": f"{r['from_branch']} → {r['to_branch']}",
                "meta": f"{r['units']:,.0f} units · expire {short_date(r['expires'])} ({int(r['days_left'])} days) · "
                f"sells {r['pace_to']:.1f} a day there, {r['pace_from']:.1f} here",
                "value": f"saves {kes_compact(r['saves'])}",
                "note": "net of both branches",
            }
            for _, r in ideas.head(7).iterrows()
        ]
        more = (
            f'<div class="k-more">And {len(ideas) - 7} more in the table below, '
            f"{kes_compact(ideas.iloc[7:]['saves'].sum())} between them.</div>"
            if len(ideas) > 7
            else ""
        )
        st.html(
            ui.card_head(
                "Suggested transfers",
                "Stock that will expire where it is, sent to a branch that sells it fast enough to clear it in time. "
                "Each saving already allows for the other branch's own stock.",
            )
            + ui.list_rows(rows)
            + more
        )
    else:
        st.html(ui.card_head("Suggested transfers", "Nothing to suggest: no other branch would sell at-risk stock in time."))

with right, st.container(key="k_card_speed"):
    if n_made:
        per_transfer = made.groupby("transfer_number").agg(
            to_dispatch=("to_dispatch", "first"),
            in_transit=("in_transit", "first"),
            total=("total_hours", "first"),
            route=("route", "first"),
        )
        slowest = per_transfer.loc[per_transfer["total"].idxmax()]
        st.html(
            ui.card_head(
                "How long transfers take",
                f"Average time at each step, over {n_made} transfer{'s' if n_made > 1 else ''}. The slowest took "
                f"<strong>{hours_text(slowest['total'])}</strong> ({esc(slowest['route'])}, {esc(slowest.name)}).",
            )
            + ui.steps(
                [("Requested", "asked for"), ("Dispatched", "left the branch"), ("Received", "arrived")],
                [hours_text(per_transfer["to_dispatch"].mean()), hours_text(per_transfer["in_transit"].mean())],
            )
            + ui.compare_rows(
                [
                    {
                        "name": "Units that arrived",
                        "share": arrived / sent if sent else 0,
                        "detail": f"{arrived:,.0f} of {sent:,.0f} sent"
                        + (" · nothing lost on the way" if arrived >= sent else f" · {sent - arrived:,.0f} missing"),
                    }
                ]
            )
        )
    else:
        st.html(ui.card_head("How long transfers take", f"No transfers were made {f.period_phrase}."))

# ===========================================================================
# 4. Routes: where stock moved vs where it should move
# ===========================================================================
with st.container(key="k_card_routes"):
    st.html(
        ui.card_head(
            "Routes",
            "Each square is one route between two branches, from the row to the column. "
            "Left: transfers actually made. Right: the savings from the suggested transfers.",
        )
    )
    made_routes = (
        made.groupby(["from_branch", "to_branch"])
        .agg(count=("transfer_number", "nunique"), value=("value", "sum"))
        .reset_index()
    )
    made_routes["label"] = made_routes["count"].astype(str)
    made_routes["value_text"] = made_routes["value"].map(kes_compact)
    idea_routes = (
        ideas.groupby(["from_branch", "to_branch"]).agg(saves=("saves", "sum"), count=("product", "count")).reset_index()
    )
    idea_routes["label"] = idea_routes["saves"].map(lambda v: kes_compact(v).replace("KES ", ""))
    idea_routes["saves_text"] = idea_routes["saves"].map(kes_compact)
    grid_left, grid_right = st.columns(2, gap="large")
    with grid_left:
        st.html('<div class="k-mini-title">Transfers made (number)</div>')
        if len(made_routes):
            st.altair_chart(
                charts.route_grid(
                    made_routes,
                    value="count",
                    label="label",
                    order=order,
                    tooltip=[
                        alt.Tooltip("from_branch:N", title="From"),
                        alt.Tooltip("to_branch:N", title="To"),
                        alt.Tooltip("count:Q", title="Transfers"),
                        alt.Tooltip("value_text:N", title="Value"),
                    ],
                ),
                theme=None,
                width="stretch",
            )
        else:
            st.html(ui.footnote("No transfers in this period."))
    with grid_right:
        st.html('<div class="k-mini-title">Suggested transfers (KES saved)</div>')
        if len(idea_routes):
            st.altair_chart(
                charts.route_grid(
                    idea_routes,
                    value="saves",
                    label="label",
                    order=order,
                    tooltip=[
                        alt.Tooltip("from_branch:N", title="From"),
                        alt.Tooltip("to_branch:N", title="To"),
                        alt.Tooltip("count:Q", title="Suggestions"),
                        alt.Tooltip("saves_text:N", title="Would save"),
                    ],
                ),
                theme=None,
                width="stretch",
            )
        else:
            st.html(ui.footnote("No suggested transfers."))

# ===========================================================================
# 5. The full lists
# ===========================================================================
with st.container(key="k_card_idea_table"):
    st.html(ui.card_head("Every suggested transfer", "Biggest saving first. Click a column heading to sort."))
    st.dataframe(
        ideas[["product", "from_branch", "to_branch", "units", "expires", "days_left", "pace_from", "pace_to", "saves", "batch_number"]],
        hide_index=True,
        height=min(440, 38 + 35 * max(len(ideas), 1) + 3),
        width="stretch",
        column_config={
            "product": st.column_config.TextColumn("Product", width="medium"),
            "from_branch": "From",
            "to_branch": "To",
            "units": st.column_config.NumberColumn("Units", format="%,.0f"),
            "expires": st.column_config.DateColumn("Expires", format="D MMM YYYY"),
            "days_left": st.column_config.NumberColumn("Days left", format="%d"),
            "pace_from": st.column_config.NumberColumn("Sells a day here", format="%.1f"),
            "pace_to": st.column_config.NumberColumn("Sells a day there", format="%.1f"),
            "saves": st.column_config.NumberColumn("Saves (KES)", format="%,.0f"),
            "batch_number": "Batch",
        },
    )

with st.container(key="k_card_made_table"):
    routes_present = made.groupby("route")["transfer_number"].nunique().sort_values(ascending=False)
    if st.session_state.get("transfer_route") not in ["All", *routes_present.index]:
        st.session_state["transfer_route"] = "All"
    head_col, pick_col = st.columns([1.3, 1], vertical_alignment="bottom")
    with pick_col, st.container(horizontal=True, horizontal_alignment="right"):
        route = st.selectbox(
            "Route",
            ["All", *routes_present.index],
            key="transfer_route",
            format_func=lambda r: f"All routes ({n_made})" if r == "All" else f"{r} ({routes_present[r]})",
            label_visibility="collapsed",
            width=260,
        )
    with head_col:
        st.html(ui.card_head("Every transfer made", "Newest first. Click a column heading to sort."))
    table = made if route == "All" else made[made["route"] == route]
    table = table.sort_values("requested", ascending=False).assign(asked=table["requested"].dt.date)
    st.dataframe(
        table[["transfer_number", "asked", "from_branch", "to_branch", "product", "sent", "arrived", "value", "total_hours", "status"]],
        hide_index=True,
        height=min(440, 38 + 35 * max(len(table), 1) + 3),
        width="stretch",
        column_config={
            "transfer_number": "Transfer",
            "asked": st.column_config.DateColumn("Requested", format="D MMM YYYY"),
            "from_branch": "From",
            "to_branch": "To",
            "product": st.column_config.TextColumn("Product", width="medium"),
            "sent": st.column_config.NumberColumn("Sent", format="%,.0f"),
            "arrived": st.column_config.NumberColumn("Arrived", format="%,.0f"),
            "value": st.column_config.NumberColumn("Value (KES)", format="%,.0f"),
            "total_hours": st.column_config.NumberColumn("Hours to arrive", format="%.0f"),
            "status": "Status",
        },
    )

st.html(
    ui.footnote(
        f"Suggestions use stock on the shelves on {long_date(f.last_day)}, the pace of sales {f.period_phrase}, "
        f"{client.TRANSIT_DAYS} days to move stock, and only savings of at least KES {client.MIN_TRANSFER_SAVING:,}. "
        f"Each saving is net: it allows for stock the receiving branch might then not sell in time. {client.demo_note()}"
    )
)
