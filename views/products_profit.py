"""Products & profit: what makes money, what isn't selling, and where margins are thin."""

import functools
from html import escape as esc

import altair as alt
import pandas as pd
import streamlit as st

from helpers import charts, client
from helpers import components as ui
from helpers.filters import page_top
from helpers.format import direction, signed_points, kes, kes_compact, pct_change, short_date, signed_pct
from helpers.sql import IN_PREVIOUS, SALE_TIME, WHERE, make_ask
from helpers.theme import tokens

t = tokens()
conn = st.connection("kovela", type="sql")  # login details come from .streamlit/secrets.toml

f = page_top(conn, "Products & profit")
ask = make_ask(conn, f)

ALL_CATEGORIES = "All categories"

# ===========================================================================
# The questions this page asks the database
# ===========================================================================
# One row per product (sold or not): this period, the previous period,
# when it last sold, and the value of the stock on the shelves now.
PRODUCT_SQL = f"""
    WITH cur AS (
        SELECT i.product_source_id                          AS id,
               SUM(i.net_amount)                            AS revenue,
               SUM(i.net_amount - i.quantity * i.unit_cost) AS profit,
               COUNT(*)                                     AS times_sold
        FROM raw.sale_items i
        JOIN raw.sales s ON s.source_id = i.sale_source_id
        WHERE {WHERE}
        GROUP BY 1
    ),
    prev AS (
        SELECT i.product_source_id                          AS id,
               SUM(i.net_amount)                            AS prev_revenue,
               SUM(i.net_amount - i.quantity * i.unit_cost) AS prev_profit
        FROM raw.sale_items i
        JOIN raw.sales s ON s.source_id = i.sale_source_id
        WHERE {IN_PREVIOUS}
        GROUP BY 1
    ),
    last_sale AS (
        SELECT i.product_source_id AS id, MAX({SALE_TIME})::date AS last_sold
        FROM raw.sale_items i
        JOIN raw.sales s ON s.source_id = i.sale_source_id
        WHERE {SALE_TIME}::date <= :end AND s.branch_source_id = ANY(:branch_ids)
        GROUP BY 1
    ),
    stock AS (
        SELECT ib.product_source_id AS id,
               SUM(ib.quantity_on_hand * COALESCE(b.unit_cost, p.current_purchase_price)) AS stock_value
        FROM raw.inventory_balances ib
        JOIN raw.products p ON p.source_id = ib.product_source_id
        LEFT JOIN raw.batches b ON b.source_id = ib.batch_source_id
        WHERE ib.branch_source_id = ANY(:branch_ids)
        GROUP BY 1
    )
    SELECT p.source_id                    AS id,
           p.product_name                 AS product,
           c.category_name                AS category,
           p.requires_prescription        AS rx,
           COALESCE(cur.revenue, 0)       AS revenue,
           COALESCE(cur.profit, 0)        AS profit,
           COALESCE(cur.times_sold, 0)    AS times_sold,
           prev.prev_revenue,
           prev.prev_profit,
           last_sale.last_sold,
           COALESCE(stock.stock_value, 0) AS stock_value
    FROM raw.products p
    JOIN raw.product_categories c ON c.source_id = p.category_source_id
    LEFT JOIN cur       ON cur.id       = p.source_id
    LEFT JOIN prev      ON prev.id      = p.source_id
    LEFT JOIN last_sale ON last_sale.id = p.source_id
    LEFT JOIN stock     ON stock.id     = p.source_id
"""

# Revenue and profit per product per week, for the little trend lines
WEEKLY_SQL = f"""
    SELECT i.product_source_id                          AS id,
           date_trunc('week', {SALE_TIME})::date        AS week,
           SUM(i.net_amount)                            AS revenue,
           SUM(i.net_amount - i.quantity * i.unit_cost) AS profit
    FROM raw.sale_items i
    JOIN raw.sales s ON s.source_id = i.sale_source_id
    WHERE {WHERE}
    GROUP BY 1, 2
"""

# ===========================================================================
# Fetch and shape the numbers
# ===========================================================================
products = ask(PRODUCT_SQL)
products["margin"] = products["profit"] / products["revenue"].where(products["revenue"] > 0)
products["growth"] = products["revenue"] / products["prev_revenue"] - 1 if f.has_previous else float("nan")
sold = products[products["revenue"] > 0].sort_values("revenue", ascending=False)
unsold = products[products["revenue"] == 0].sort_values("stock_value", ascending=False)
if sold.empty:
    st.info("No sales in this period for this branch. Pick a longer period or another branch.")
    st.stop()

# whole weeks inside the period only (a cut-off week would look like a drop)
weekly = ask(WEEKLY_SQL)
weekly["week"] = pd.to_datetime(weekly["week"])
weekly = weekly[(weekly["week"] >= pd.Timestamp(f.start)) & (weekly["week"] + pd.Timedelta(days=6) <= pd.Timestamp(f.end))]
weeks = sorted(weekly["week"].unique())
week_totals = weekly.groupby("week")[["revenue", "profit"]].sum().reindex(weeks)
by_product = weekly.pivot_table(index="id", columns="week", values="revenue", aggfunc="sum").reindex(columns=weeks).fillna(0)
sold["trend"] = sold["id"].map(lambda i: by_product.loc[i].tolist() if i in by_product.index else [0.0] * len(weeks))

categories = (
    products.groupby("category")
    .agg(revenue=("revenue", "sum"), profit=("profit", "sum"), prev_revenue=("prev_revenue", "sum"))
    .reset_index()
)
categories = categories[categories["revenue"] > 0]
categories["margin"] = categories["profit"] / categories["revenue"]
categories["growth"] = (
    categories["revenue"] / categories["prev_revenue"].where(categories["prev_revenue"] > 0) - 1
    if f.has_previous
    else float("nan")
)

revenue, profit = sold["revenue"].sum(), sold["profit"].sum()
margin = profit / revenue
top10_share = sold.head(10)["revenue"].sum() / revenue
prev_revenue, prev_profit = products["prev_revenue"].sum(), products["prev_profit"].sum()
compare = f.has_previous and prev_revenue > 0

# The category picked by clicking the chart (kept while you move around the app)
if st.session_state.get("category") not in [ALL_CATEGORIES, *categories["category"]]:
    st.session_state["category"] = ALL_CATEGORIES
focus = st.session_state["category"]

# ===========================================================================
# 1. The brief
# ===========================================================================
best = categories.loc[categories["profit"].idxmax()]
thinnest = categories.loc[categories["margin"].idxmin()]
best_margin = f"{best['margin']:.1%}"
head = (
    f"Your most profitable category is {esc(best['category'])}: "
    f"{ui.hl(kes_compact(best['profit']))} profit at a {ui.hl(best_margin)} margin."
)
parts = [f"Your top 10 products bring in <strong>{top10_share:.0%}</strong> of revenue."]
if len(unsold):
    n = len(unsold)
    parts.append(
        f"<strong>{n} product{'s' if n > 1 else ''}</strong> had no sales {f.period_phrase}, "
        f"with <strong>{kes_compact(unsold['stock_value'].sum())}</strong> of stock on the shelves."
    )
else:
    parts.append(f"Every product sold at least once {f.period_phrase}.")
parts.append(f"The thinnest margin is in {esc(thinnest['category'])} ({thinnest['margin']:.1%}).")
st.html(ui.brief(head, " ".join(parts)))

# ===========================================================================
# 2. Headline numbers
# ===========================================================================
if compare:
    points = (margin - prev_profit / prev_revenue) * 100
    margin_delta = {"delta": signed_points(points), "way": direction(points / 100, flat=0.0005)}
else:
    margin_delta = {}
st.html(
    ui.kpi_strip(
        [
            {
                "label": "Gross profit",
                "value": kes_compact(profit),
                "sub": f"on {kes_compact(revenue)} of sales",
                "change": pct_change(profit, prev_profit) if compare else None,
                "spark": week_totals["profit"].tolist(),
            },
            {
                "label": "Gross margin",
                "value": f"{margin:.1%}",
                "sub": "of every shilling kept as profit",
                "spark": (week_totals["profit"] / week_totals["revenue"]).tolist(),
                **margin_delta,
            },
            {
                "label": "Products selling",
                "value": f"{len(sold)} of {len(products)}",
                "sub": f"{len(unsold)} with no sales" if len(unsold) else "every product sold",
            },
            {
                "label": "Top 10 products",
                "value": f"{top10_share:.0%}",
                "sub": "of revenue comes from them",
            },
        ],
        compare_label=f.compare_label,
        spark_colour=t["violet"],
    )
)

# ===========================================================================
# 3. Where the profit comes from (click a category) + the product map
# ===========================================================================
left, right = st.columns([1, 1.25], gap="medium")


def reset_category_chart():
    st.session_state["category_chart_round"] = st.session_state.get("category_chart_round", 0) + 1


def pick_category(key):
    picked = st.session_state[key].selection.get("pick") or []
    st.session_state["category"] = picked[0]["category"] if picked else ALL_CATEGORIES


with left, st.container(key="k_card_categories"):
    head_col, button_col = st.columns([3, 1], vertical_alignment="top")
    with head_col:
        st.html(
            ui.card_head(
                "Where the profit comes from",
                "Bar length is revenue; the violet part is profit, with profit and margin on the right. "
                "Click a category to pick out its products.",
                ui.legend([("Profit", t["violet"], "bar"), ("Cost of stock", t["violet_soft"], "bar")]),
            )
        )
    with button_col:
        if focus != ALL_CATEGORIES:

            def show_all_categories():
                st.session_state["category"] = ALL_CATEGORIES
                reset_category_chart()

            st.button("Show all", on_click=show_all_categories, icon=":material/close:", type="tertiary")

    wide = categories.copy()
    wide["focus"] = (focus == ALL_CATEGORIES) | (wide["category"] == focus)
    wide["margin_text"] = wide["margin"].map("{:.1%}".format)
    wide["profit_text"] = wide["profit"].map(kes_compact)
    wide["revenue_text"] = wide["revenue"].map(kes_compact)
    wide["growth_text"] = wide["growth"].map(lambda g: signed_pct(g) if pd.notna(g) else "–")
    long = pd.concat(
        [
            wide.assign(part="Profit", amount=wide["profit"], part_order=0),
            wide.assign(part="Cost of stock", amount=wide["revenue"] - wide["profit"], part_order=1),
        ]
    )
    tooltip = [
        alt.Tooltip("category:N", title="Category"),
        alt.Tooltip("revenue_text:N", title="Revenue"),
        alt.Tooltip("profit_text:N", title="Profit"),
        alt.Tooltip("margin_text:N", title="Margin"),
    ]
    if f.has_previous:
        tooltip.append(alt.Tooltip("growth_text:N", title="Revenue growth"))

    chart_key = f"category_chart_{st.session_state.get('category_chart_round', 0)}"
    st.altair_chart(
        charts.profit_bars(long, wide, tooltip),
        theme=None,
        width="stretch",
        key=chart_key,
        on_select=functools.partial(pick_category, chart_key),
        selection_mode="pick",
    )

with right, st.container(key="k_card_map"):
    mid_revenue, mid_margin = sold["revenue"].median(), sold["margin"].median()
    sub = (
        "Each dot is a product. Further right sells more; higher up keeps more of each sale as profit. "
        "The lines mark the middle product on each measure."
    )
    # the analyst's flag: a big seller that keeps very little
    watch = sold[(sold["revenue"] >= mid_revenue) & (sold["margin"] <= mid_margin - 0.05)]
    if len(watch):
        w = watch.iloc[0]
        sub += f" Worth a look: <strong>{esc(w['product'])}</strong> sells {kes_compact(w['revenue'])} but keeps only {w['margin']:.0%}."
    key_items = []
    if focus != ALL_CATEGORIES:
        key_items = [(focus, t["violet"], "dot"), ("Other products", t["violet_soft"], "dot")]
    st.html(ui.card_head("Every product at a glance", sub, ui.legend(key_items) if key_items else ""))

    dots = sold.copy()
    dots["focus"] = (focus == ALL_CATEGORIES) | (dots["category"] == focus)
    dots["revenue_text"] = dots["revenue"].map(kes_compact)
    dots["margin_text"] = dots["margin"].map("{:.1%}".format)
    dots["profit_text"] = dots["profit"].map(kes_compact)
    dots["growth_text"] = dots["growth"].map(lambda g: signed_pct(g) if pd.notna(g) else "–")
    tooltip = [
        alt.Tooltip("product:N", title="Product"),
        alt.Tooltip("category:N", title="Category"),
        alt.Tooltip("revenue_text:N", title="Revenue"),
        alt.Tooltip("margin_text:N", title="Margin"),
        alt.Tooltip("profit_text:N", title="Profit"),
    ]
    if f.has_previous:
        tooltip.append(alt.Tooltip("growth_text:N", title="Revenue growth"))
    st.altair_chart(
        charts.product_map(dots.drop(columns=["trend", "last_sold"]), mid_revenue, mid_margin, tooltip),
        theme=None,
        width="stretch",
    )

# ===========================================================================
# 4. Every product, as a sortable table
# ===========================================================================
with st.container(key="k_card_table"):
    table = sold if focus == ALL_CATEGORIES else sold[sold["category"] == focus]
    scope = "every product that sold" if focus == ALL_CATEGORIES else f"every {esc(focus)} product that sold"
    st.html(
        ui.card_head(
            "Product league table",
            f"Ranked by revenue, {scope} {f.period_phrase}. Click a column heading to sort.",
        )
    )
    columns = {
        "product": st.column_config.TextColumn("Product", width="medium"),
        "category": st.column_config.TextColumn("Category"),
        "revenue": st.column_config.NumberColumn("Revenue (KES)", format="%,.0f"),
        "profit": st.column_config.NumberColumn("Profit (KES)", format="%,.0f"),
        "margin_pct": st.column_config.NumberColumn("Margin", format="%.1f%%"),
        "times_sold": st.column_config.NumberColumn("Times sold", format="%,d"),
        "trend": st.column_config.LineChartColumn("Weekly revenue", y_min=0, width="medium"),
    }
    shown = table.assign(margin_pct=table["margin"] * 100)
    order = ["product", "category", "revenue", "profit", "margin_pct", "times_sold"]
    if f.has_previous:
        shown = shown.assign(growth_pct=table["growth"] * 100)
        columns["growth_pct"] = st.column_config.NumberColumn("vs previous", format="%+.1f%%")
        order.append("growth_pct")
    order.append("trend")
    height = min(420, 38 + 35 * len(shown) + 3)  # no empty rows when the list is short
    st.dataframe(shown[order], hide_index=True, column_config=columns, height=height, width="stretch")

# ===========================================================================
# 5. What isn't selling, and prescription vs over the counter
# ===========================================================================
left, right = st.columns([1.35, 1], gap="medium")

with left, st.container(key="k_card_unsold"):
    if len(unsold):
        total_stock = unsold["stock_value"].sum()
        top3 = unsold.head(3)["stock_value"].sum() / total_stock if total_stock else 0
        sub = (
            f"<strong>{len(unsold)}</strong> product{'s' if len(unsold) > 1 else ''} had no sales {f.period_phrase}. "
            f"They hold <strong>{kes_compact(total_stock)}</strong> of stock, valued at cost"
            + (f"; {top3:.0%} of it sits in the first three." if len(unsold) > 3 else ".")
        )
        rows = [
            {
                "name": r["product"],
                "tag": "Rx" if r["rx"] else "",
                "meta": f"{r['category']} · "
                + ("never sold" if pd.isna(r["last_sold"]) else f"last sold {short_date(pd.Timestamp(r['last_sold']))}"),
                "value": kes_compact(r["stock_value"]),
                "note": "on the shelves",
            }
            for _, r in unsold.head(5).iterrows()
        ]
        more = ""
        if len(unsold) > 5:
            rest = unsold.iloc[5:]
            more = f'<div class="k-more">And {len(rest)} more, holding {kes_compact(rest["stock_value"].sum())} between them.</div>'
        st.html(ui.card_head("Not selling", sub) + ui.list_rows(rows) + more)
    else:
        slowest = sold.tail(5).iloc[::-1]
        rows = [
            {
                "name": r["product"],
                "tag": "Rx" if r["rx"] else "",
                "meta": r["category"],
                "value": kes_compact(r["revenue"]),
                "note": f"sold {int(r['times_sold'])} times",
            }
            for _, r in slowest.iterrows()
        ]
        st.html(ui.card_head("Slowest sellers", f"Every product sold {f.period_phrase}. These sold least.") + ui.list_rows(rows))

with right, st.container(key="k_card_rx"):
    groups = sold.groupby("rx")[["revenue", "profit"]].sum()
    rows, margins = [], {}
    for is_rx, name in [(False, "Over the counter"), (True, "Prescription")]:
        if is_rx in groups.index:
            g = groups.loc[is_rx]
            margins[is_rx] = g["profit"] / g["revenue"]
            rows.append(
                {
                    "name": name,
                    "share": g["revenue"] / revenue,
                    "detail": f"{kes_compact(g['revenue'])} of sales · {margins[is_rx]:.1%} margin",
                }
            )
    sub = ""
    if len(margins) == 2:
        rx_share = groups.loc[True, "revenue"] / revenue
        sub = (
            f"Prescription medicines bring in {rx_share:.0%} of revenue at a {margins[True]:.1%} margin, "
            f"against {margins[False]:.1%} over the counter."
        )
        rx_unsold = int(unsold["rx"].sum())
        if len(unsold) and rx_unsold * 2 >= len(unsold):
            sub += f" {rx_unsold} of the {len(unsold)} products not selling need a prescription."
    leaders = []
    for is_rx, name in [(False, "over the counter"), (True, "prescription")]:
        group = sold[sold["rx"] == is_rx]
        if len(group):
            top = group.iloc[0]  # sold is already ranked by revenue
            leaders.append(
                {
                    "name": top["product"],
                    "meta": f"Top {name} seller · {top['category']}",
                    "value": kes_compact(top["revenue"]),
                    "note": f"{top['margin']:.1%} margin",
                }
            )
    st.html(ui.card_head("Prescription vs over the counter", sub) + ui.compare_rows(rows) + ui.list_rows(leaders))

# ===========================================================================
# 6. The numbers behind the charts
# ===========================================================================
with st.expander("Numbers behind these charts"):
    tab_cat, tab_unsold = st.tabs(["Categories", "Products not selling"])
    with tab_cat:
        cat_table = categories.sort_values("profit", ascending=False).assign(
            margin_pct=categories["margin"] * 100, growth_pct=categories["growth"] * 100
        )
        st.dataframe(
            cat_table[["category", "revenue", "profit", "margin_pct"] + (["growth_pct"] if f.has_previous else [])],
            hide_index=True,
            column_config={
                "category": "Category",
                "revenue": st.column_config.NumberColumn("Revenue (KES)", format="%,.0f"),
                "profit": st.column_config.NumberColumn("Profit (KES)", format="%,.0f"),
                "margin_pct": st.column_config.NumberColumn("Margin", format="%.1f%%"),
                "growth_pct": st.column_config.NumberColumn("Revenue growth", format="%+.1f%%"),
            },
        )
    with tab_unsold:
        st.dataframe(
            unsold[["product", "category", "rx", "stock_value", "last_sold"]],
            hide_index=True,
            column_config={
                "product": "Product",
                "category": "Category",
                "rx": st.column_config.CheckboxColumn("Prescription"),
                "stock_value": st.column_config.NumberColumn("Stock at cost (KES)", format="%,.0f"),
                "last_sold": st.column_config.DateColumn("Last sold", format="D MMM YYYY"),
            },
        )

st.html(
    ui.footnote(
        "Profit is revenue minus what the stock cost to buy. Stock is valued at its purchase cost and shows "
        f"what's on the shelves now. {client.demo_note()}"
    )
)
