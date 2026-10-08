"""Suppliers: what you buy from whom, whether they deliver in full and on time, and at what price."""

from html import escape as esc

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from helpers import charts, client
from helpers import components as ui
from helpers.filters import page_top
from helpers.format import kes_compact, pct_change, short_date, signed_points
from helpers.sql import make_ask
from helpers.theme import tokens

t = tokens()
conn = st.connection("kovela", type="sql")  # login details come from .streamlit/secrets.toml

f = page_top(conn, "Suppliers")
ask = make_ask(conn, f)

LATE = "#FAB219"  # status colour for late deliveries (always shown with its label)

# ===========================================================================
# The questions this page asks the database
# ===========================================================================
# Every line ordered in the period, with what arrived, the price, and the batch's expiry date
LINES_SQL = """
    SELECT pi.supplier_source_id                       AS supplier_id,
           su.supplier_name                            AS supplier,
           pi.product_source_id                        AS id,
           p.product_name                              AS product,
           pi.purchase_source_id                       AS order_id,
           pi.ordered_quantity                         AS ordered,
           pi.received_quantity                        AS received,
           pi.unit_cost,
           (pu.received_at AT TIME ZONE 'UTC')::date   AS received_on,
           b.expiry_date
    FROM raw.purchase_items pi
    JOIN raw.purchases pu ON pu.source_id = pi.purchase_source_id
    JOIN raw.suppliers su ON su.source_id = pi.supplier_source_id
    JOIN raw.products  p  ON p.source_id  = pi.product_source_id
    LEFT JOIN raw.batches b ON b.source_id = pi.batch_source_id
    WHERE (pu.ordered_at AT TIME ZONE 'UTC')::date BETWEEN :start AND :end
      AND pi.branch_source_id = ANY(:branch_ids)
"""

# Every delivery due in the period: when it was promised, when it came, how much
DELIVERY_SQL = """
    SELECT d.source_id                            AS delivery,
           su.supplier_name                       AS supplier,
           d.branch_source_id                     AS branch_id,
           d.expected_at  AT TIME ZONE 'UTC'      AS expected,
           d.delivered_at AT TIME ZONE 'UTC'      AS delivered,
           d.ordered_quantity                     AS ordered,
           d.delivered_quantity                   AS delivered_qty,
           d.delivery_status                      AS status
    FROM raw.supplier_deliveries d
    JOIN raw.suppliers su ON su.source_id = d.supplier_source_id
    WHERE (d.expected_at AT TIME ZONE 'UTC')::date BETWEEN :start AND :end
      AND d.branch_source_id = ANY(:branch_ids)
"""

SUPPLIERS_SQL = "SELECT supplier_name AS supplier, payment_terms_days FROM raw.suppliers"

# ===========================================================================
# Fetch and shape the numbers
# ===========================================================================


def deliveries_for(start=None, end=None):
    frame = ask(DELIVERY_SQL, start, end)
    frame["expected"] = pd.to_datetime(frame["expected"])
    frame["delivered"] = pd.to_datetime(frame["delivered"])
    frame["days_late"] = (frame["delivered"] - frame["expected"]).dt.days
    frame["on_time"] = frame["days_late"] <= 0
    return frame


lines = ask(LINES_SQL)
deliveries = deliveries_for()
if lines.empty and deliveries.empty:
    st.info("No orders or deliveries in this period. Pick a longer period or another branch.")
    st.stop()

lines["spend"] = lines["received"] * lines["unit_cost"]
lines["shelf_life"] = (pd.to_datetime(lines["expiry_date"]) - pd.to_datetime(lines["received_on"])).dt.days

# Price: for each product bought from more than one supplier, what did the cheapest supplier charge?
avg_cost = (
    lines.groupby(["id", "supplier"])
    .apply(lambda g: np.average(g["unit_cost"], weights=g["received"].clip(lower=0.001)), include_groups=False)
    .rename("avg_cost")
    .reset_index()
)
cheapest = avg_cost.loc[avg_cost.groupby("id")["avg_cost"].idxmin(), ["id", "supplier", "avg_cost"]].rename(
    columns={"supplier": "cheapest_supplier", "avg_cost": "cheapest_cost"}
)
several = avg_cost.groupby("id")["supplier"].nunique()
lines = lines.merge(cheapest, on="id", how="left")
lines["compared"] = lines["id"].map(several) > 1
lines["at_cheapest"] = lines["received"] * lines["cheapest_cost"]
lines["overpaid"] = np.where(lines["compared"], (lines["spend"] - lines["at_cheapest"]).clip(lower=0), 0)

# One row per supplier: the scorecard
per_supplier = (
    lines.groupby("supplier")
    .agg(
        spend=("spend", "sum"),
        orders=("order_id", "nunique"),
        ordered=("ordered", "sum"),
        received=("received", "sum"),
        products=("id", "nunique"),
        shelf_life=("shelf_life", "mean"),
        shortest_life=("shelf_life", "min"),
        # share of what they delivered that arrived with less shelf life than the target
        short_share=("shelf_life", lambda d: (d < client.MIN_SHELF_LIFE_DAYS).mean() if d.notna().any() else float("nan")),
        overpaid=("overpaid", "sum"),
    )
    .join(
        lines[lines["compared"]].groupby("supplier").agg(cmp_spend=("spend", "sum"), cmp_cheapest=("at_cheapest", "sum"))
    )
    .join(
        deliveries.groupby("supplier").agg(
            deliveries=("delivery", "count"),
            on_time=("on_time", "sum"),
            # how late the late ones were (early deliveries would otherwise cancel them out)
            late_by=("days_late", lambda d: d[d > 0].mean() if (d > 0).any() else 0.0),
        ),
        how="outer",
    )
    .reset_index()
    .sort_values("spend", ascending=False)
)
per_supplier["fill"] = per_supplier["received"] / per_supplier["ordered"]
per_supplier["on_time_rate"] = per_supplier["on_time"] / per_supplier["deliveries"]
per_supplier["price_gap"] = per_supplier["cmp_spend"] / per_supplier["cmp_cheapest"] - 1

total_spend = lines["spend"].sum()
fill = lines["received"].sum() / lines["ordered"].sum() if lines["ordered"].sum() else None
on_time = deliveries["on_time"].mean() if len(deliveries) else None
overpaid = lines["overpaid"].sum()

# ===========================================================================
# 1. The brief
# ===========================================================================
if overpaid > 0.005 * max(total_spend, 1):
    head = (
        f"You paid {ui.hl(kes_compact(overpaid))} more than you needed to, by buying products that "
        "another supplier sold for less."
    )
else:
    head = f"You bought {ui.hl(kes_compact(total_spend))} of stock {f.period_phrase}."
parts = []
rated = per_supplier[per_supplier["deliveries"] >= 3]
if len(rated):
    worst = rated.loc[rated["on_time_rate"].idxmin()]
    best = rated.loc[rated["on_time_rate"].idxmax()]
    if worst["on_time_rate"] < client.ON_TIME_TARGET:
        parts.append(
            f"<strong>{esc(worst['supplier'])}</strong> delivered on time only {int(worst['on_time'])} of "
            f"{int(worst['deliveries'])} times (the late ones by {worst['late_by']:.1f} days on average) and sent "
            f"{worst['fill']:.0%} of what you ordered."
        )
    if best["on_time_rate"] >= client.ON_TIME_TARGET and best["supplier"] != worst["supplier"]:
        parts.append(
            f"<strong>{esc(best['supplier'])}</strong> delivered "
            + ("all " if best["on_time"] == best["deliveries"] else f"{int(best['on_time'])} of ")
            + f"{int(best['deliveries'])} orders on time."
        )
short = lines[lines["shelf_life"] < client.MIN_SHELF_LIFE_DAYS]
if len(short):
    s = short.loc[short["shelf_life"].idxmin()]
    days = int(s["shelf_life"])
    when = (
        "already past its expiry date" if days < 0
        else "on the day it expired" if days == 0
        else f"with only {days} day{'s' if days != 1 else ''} left before it expired"
    )
    parts.append(f"<strong>{esc(s['supplier'])}</strong> sent {esc(s['product'])} {when}.")
st.html(ui.brief(head, " ".join(parts)))

# ===========================================================================
# 2. Headline numbers
# ===========================================================================
before_lines = ask(LINES_SQL, f.prev_start, f.prev_end) if f.has_previous else None
before_deliveries = deliveries_for(f.prev_start, f.prev_end) if f.has_previous else None


def points_delta(now, before, flat=0.005):
    if now is None or before is None:
        return {}
    change = now - before
    way = "flat" if abs(change) < flat else ("up" if change > 0 else "down")
    return {"delta": signed_points(change * 100), "way": way}


fill_before = (
    before_lines["received"].sum() / before_lines["ordered"].sum()
    if before_lines is not None and before_lines["ordered"].sum()
    else None
)
on_time_before = before_deliveries["on_time"].mean() if before_deliveries is not None and len(before_deliveries) else None
spend_before = (before_lines["received"] * before_lines["unit_cost"]).sum() if before_lines is not None else None
st.html(
    ui.kpi_strip(
        [
            {
                "label": "Bought from suppliers",
                "value": kes_compact(total_spend),
                "sub": f"{lines['order_id'].nunique()} orders · {lines['supplier'].nunique()} suppliers",
                # neutral: buying more or less isn't good or bad in itself
                **(
                    {"delta": f"{pct_change(total_spend, spend_before):+.0%}".replace("-", "−"), "way": "flat",
                     "arrow": "↑" if total_spend > spend_before else "↓"}
                    if spend_before
                    else {}
                ),
            },
            {
                "label": "Delivered on time",
                "value": f"{on_time:.0%}" if on_time is not None else "–",
                "sub": f"{int(deliveries['on_time'].sum())} of {len(deliveries)} deliveries" if len(deliveries) else "no deliveries",
                **points_delta(on_time, on_time_before),
            },
            {
                "label": "Order filled",
                "value": f"{fill:.0%}" if fill is not None else "–",
                "sub": "of the quantity ordered arrived",
                **points_delta(fill, fill_before),
            },
            {
                "label": "Paid above cheapest",
                "value": kes_compact(overpaid),
                "sub": f"{overpaid / total_spend:.1%} of spend" if total_spend else "",
            },
        ],
        compare_label=f.compare_label,
        spark_colour=t["violet"],
    )
)

# ===========================================================================
# 3. The scorecard
# ===========================================================================


def rate(value, good, watch, higher_is_better=True):
    """'good' / 'watch' / 'poor' for a value against two thresholds."""
    if value is None or pd.isna(value):
        return None
    if higher_is_better:
        return "good" if value >= good else ("watch" if value >= watch else "poor")
    return "good" if value <= good else ("watch" if value <= watch else "poor")


with st.container(key="k_card_score"):
    st.html(
        ui.card_head(
            "Supplier scorecard",
            f"Biggest suppliers first. Targets: at least {client.FILL_TARGET:.0%} of each order filled, "
            f"{client.ON_TIME_TARGET:.0%} of deliveries on time, nothing arriving with under {client.MIN_SHELF_LIFE_DAYS} "
            f"days of shelf life, and prices within {client.PRICE_GAP_WATCH:.0%} of the cheapest supplier.",
            ui.legend([("On target", "#0CA30C", "dot"), ("Watch", "#FAB219", "dot"), ("Below target", "#D03B3B", "dot")]),
        )
    )
    top_spend = per_supplier["spend"].max() or 1
    rows = []
    for _, r in per_supplier.iterrows():
        n_del = 0 if pd.isna(r["deliveries"]) else int(r["deliveries"])
        rows.append(
            [
                {"text": r["supplier"], "sub": f"{int(r['products']) if pd.notna(r['products']) else 0} products"},
                {"text": kes_compact(r["spend"]) if pd.notna(r["spend"]) else "–", "bar": (r["spend"] or 0) / top_spend if pd.notna(r["spend"]) else 0},
                {"text": f"{int(r['orders'])}" if pd.notna(r["orders"]) else "–"},
                {
                    "text": f"{r['fill']:.0%}" if pd.notna(r["fill"]) else "–",
                    "status": rate(r["fill"], client.FILL_TARGET, client.FILL_TARGET - 0.07),
                },
                {
                    "text": f"{int(r['on_time'])} of {n_del}" if n_del else "–",
                    "sub": (f"late ones by {r['late_by']:.1f} days" if r["late_by"] > 0 else "never late") if n_del else "",
                    "status": rate(r["on_time_rate"], client.ON_TIME_TARGET, client.ON_TIME_TARGET - 0.2) if n_del else None,
                },
                {
                    "text": f"{r['shelf_life']:.0f} days" if pd.notna(r["shelf_life"]) else "–",
                    "sub": (
                        f"{r['short_share']:.0%} short-dated · shortest {r['shortest_life']:.0f}"
                        if pd.notna(r["short_share"]) and r["short_share"] > 0
                        else "none short-dated"
                    )
                    if pd.notna(r["shortest_life"])
                    else "",
                    # good when nothing arrived short-dated; watch up to 1 in 5; poor beyond
                    "status": rate(r["short_share"], 0.0, 0.2, higher_is_better=False),
                },
                {
                    "text": (
                        "cheapest" if r["price_gap"] < 0.0005 else f"{r['price_gap']:+.1%}"
                    ) if pd.notna(r["price_gap"]) else "–",
                    "sub": kes_compact(r["overpaid"]) + " extra" if pd.notna(r["overpaid"]) and r["overpaid"] > 0 else "",
                    "status": rate(r["price_gap"], client.PRICE_GAP_WATCH, client.PRICE_GAP_POOR, higher_is_better=False),
                },
            ]
        )
    st.html(
        ui.scorecard(
            ["Supplier", "Bought", "Orders", "Order filled", "On time", "Shelf life on arrival", "Price vs cheapest"],
            rows,
        )
    )

# ===========================================================================
# 4. How late each delivery was
# ===========================================================================
with st.container(key="k_card_late"):
    if len(deliveries):
        strip = (
            deliveries.groupby(["supplier", "days_late"])
            .agg(count=("delivery", "count"), on_time=("on_time", "first"))
            .reset_index()
        )
        strip["when"] = np.where(strip["on_time"], "On time or early", "Late")
        strip["days_text"] = strip["days_late"].map(
            lambda d: "on the day" if d == 0 else (f"{abs(d)} day{'s' if abs(d) != 1 else ''} {'late' if d > 0 else 'early'}")
        )
        late_count = int((~deliveries["on_time"]).sum())
        st.html(
            ui.card_head(
                "How late each delivery was",
                f"Each dot is a delivery (bigger dots are several on the same day), against the day it was promised. "
                f"<strong>{late_count} of {len(deliveries)}</strong> came late, the latest by "
                f"{int(deliveries['days_late'].max())} days.",
                ui.legend([("On time or early", t["violet"], "dot"), ("Late", LATE, "dot")]),
            )
        )
        st.altair_chart(
            charts.dot_strip(
                strip,
                x="days_late",
                y="supplier",
                y_order=per_supplier["supplier"].tolist(),
                colour_field="when",
                colours={"On time or early": t["violet"], "Late": LATE},
                size_field="count",
                tooltip=[
                    alt.Tooltip("supplier:N", title="Supplier"),
                    alt.Tooltip("days_text:N", title="Arrived"),
                    alt.Tooltip("count:Q", title="Deliveries"),
                ],
                x_title="Days after the promised day (negative = early)",
            ),
            theme=None,
            width="stretch",
        )
    else:
        st.html(ui.card_head("How late each delivery was", f"No deliveries were due {f.period_phrase}."))

# ===========================================================================
# 5. Paying more than you need to + short shelf life
# ===========================================================================
left, right = st.columns(2, gap="medium")

with left, st.container(key="k_card_price"):
    by_product = (
        lines[lines["overpaid"] > 0]
        .groupby(["product", "supplier", "cheapest_supplier"])
        .agg(overpaid=("overpaid", "sum"), paid=("unit_cost", "mean"), cheapest=("cheapest_cost", "first"))
        .reset_index()
        .sort_values("overpaid", ascending=False)
    )
    if len(by_product):
        rows = [
            {
                "name": r["product"],
                "tag": r["supplier"].split()[0],
                "meta": f"Paid KES {r['paid']:,.0f} each; {r['cheapest_supplier']} charged KES {r['cheapest']:,.0f} "
                f"({r['paid'] / r['cheapest'] - 1:.0%} less)",
                "value": kes_compact(r["overpaid"]),
                "note": "paid extra",
            }
            for _, r in by_product.head(6).iterrows()
        ]
        st.html(
            ui.card_head(
                "Where you're paying more",
                "Products you bought from more than one supplier, and what you'd have saved buying all of it from "
                "the cheapest. Use these prices when you next order or negotiate.",
            )
            + ui.list_rows(rows)
        )
    else:
        st.html(ui.card_head("Where you're paying more", "No product was bought for more than its cheapest supplier charged."))

with right, st.container(key="k_card_shelf"):
    if len(short):
        worst_short = short.sort_values("shelf_life").head(6)
        rows = [
            {
                "name": r["product"],
                "tag": r["supplier"].split()[0],
                "meta": f"Delivered {short_date(pd.Timestamp(r['received_on']))}, expires "
                f"{short_date(pd.Timestamp(r['expiry_date']))}",
                "value": f"{int(r['shelf_life'])} days",
                "note": f"{r['received']:,.0f} units",
            }
            for _, r in worst_short.iterrows()
        ]
        st.html(
            ui.card_head(
                "Arrived close to expiry",
                f"Deliveries with less than {client.MIN_SHELF_LIFE_DAYS} days before they expire. Stock like this is "
                "likely to expire on the shelf: ask for fresher stock, or refuse short-dated deliveries.",
            )
            + ui.list_rows(rows)
        )
    else:
        st.html(
            ui.card_head(
                "Arrived close to expiry",
                f"Every delivery arrived with at least {client.MIN_SHELF_LIFE_DAYS} days before it expires.",
            )
        )

# ===========================================================================
# 6. Every delivery
# ===========================================================================
with st.container(key="k_card_deliveries"):
    views = {
        "All": deliveries,
        "Late": deliveries[~deliveries["on_time"]],
        "Short": deliveries[deliveries["delivered_qty"] < deliveries["ordered"]],
    }
    labels = {"All": "All deliveries", "Late": "Late deliveries", "Short": "Not everything arrived"}
    if st.session_state.get("delivery_view") not in views:
        st.session_state["delivery_view"] = "All"
    head_col, pick_col = st.columns([1.3, 1], vertical_alignment="bottom")
    with pick_col, st.container(horizontal=True, horizontal_alignment="right"):
        choice = st.selectbox(
            "Show",
            list(views),
            key="delivery_view",
            format_func=lambda v: f"{labels[v]} ({len(views[v])})",
            label_visibility="collapsed",
            width=260,
        )
    with head_col:
        st.html(ui.card_head("Every delivery", "Most recent first. Click a column heading to sort."))
    names = dict(zip(f.branches["source_id"], f.branches["short"]))
    table = views[choice].sort_values("expected", ascending=False)
    table = table.assign(
        branch=table["branch_id"].map(names),
        promised=table["expected"].dt.date,
        arrived=table["delivered"].dt.date,
        filled=table["delivered_qty"] / table["ordered"] * 100,
    )
    st.dataframe(
        table[["supplier", "branch", "promised", "arrived", "days_late", "ordered", "delivered_qty", "filled"]],
        hide_index=True,
        height=min(440, 38 + 35 * max(len(table), 1) + 3),
        width="stretch",
        column_config={
            "supplier": st.column_config.TextColumn("Supplier", width="medium"),
            "branch": "Branch",
            "promised": st.column_config.DateColumn("Promised", format="D MMM YYYY"),
            "arrived": st.column_config.DateColumn("Arrived", format="D MMM YYYY"),
            "days_late": st.column_config.NumberColumn("Days late", format="%d"),
            "ordered": st.column_config.NumberColumn("Ordered", format="%,.0f"),
            "delivered_qty": st.column_config.NumberColumn("Delivered", format="%,.0f"),
            "filled": st.column_config.NumberColumn("Filled", format="%.0f%%"),
        },
    )

st.html(
    ui.footnote(
        f"Orders placed and deliveries due {f.period_phrase}. Spend is what arrived × the price paid. 'Paid above "
        "cheapest' compares each product's price with the cheapest supplier of the same product in the same period. "
        f"Targets are set in client.toml. {client.demo_note()}"
    )
)
