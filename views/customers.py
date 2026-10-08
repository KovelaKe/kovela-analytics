"""Customers: how much comes from named customers, whether they come back, and who has gone quiet."""

from html import escape as esc

import altair as alt
import pandas as pd
import streamlit as st

from helpers import charts
from helpers import components as ui
from helpers.filters import page_top
from helpers.format import direction, signed_points, kes, kes_compact, long_date, pct_change, short_date, signed_pct
from helpers.sql import SALE_TIME, WHERE, make_ask
from helpers.theme import tokens

t = tokens()
conn = st.connection("kovela", type="sql")  # login details come from .streamlit/secrets.toml

f = page_top(conn, "Customers")
ask = make_ask(conn, f)

TYPE_NAMES = {"WALKIN": "Walk-in", "REGULAR": "Regular", "CORPORATE": "Corporate"}
ALL_TYPES = "All types"

# ===========================================================================
# The questions this page asks the database
# ===========================================================================
# How many sales (and how much money) came from named customers vs walk-ins
SHARE_SQL = f"""
    SELECT COUNT(*)                                                         AS sales,
           COUNT(s.customer_source_id)                                      AS named_sales,
           COALESCE(SUM(s.total_amount), 0)                                 AS revenue,
           COALESCE(SUM(s.total_amount) FILTER (WHERE s.customer_source_id IS NOT NULL), 0) AS named_revenue
    FROM raw.sales s
    WHERE {WHERE}
"""

# One row per customer: this period, the previous period, and their whole history up to the end date
CUSTOMER_SQL = f"""
    WITH visits AS (
        SELECT s.customer_source_id AS id, {SALE_TIME} AS t, s.total_amount
        FROM raw.sales s
        WHERE s.customer_source_id IS NOT NULL
          AND {SALE_TIME}::date <= :end
          AND s.branch_source_id = ANY(:branch_ids)
    ),
    gaps AS (
        SELECT id, EXTRACT(EPOCH FROM t - LAG(t) OVER (PARTITION BY id ORDER BY t)) / 86400 AS days
        FROM visits
    ),
    usual AS (
        -- the typical number of days between one visit and the next
        SELECT id, percentile_cont(0.5) WITHIN GROUP (ORDER BY days) AS usual_gap
        FROM gaps
        WHERE days IS NOT NULL
        GROUP BY id
    )
    SELECT c.source_id                                                         AS id,
           c.customer_name                                                     AS name,
           c.customer_type                                                     AS type,
           COUNT(v.t) FILTER (WHERE v.t::date >= :start)                       AS visits,
           COALESCE(SUM(v.total_amount) FILTER (WHERE v.t::date >= :start), 0) AS spend,
           COUNT(v.t) FILTER (WHERE v.t::date BETWEEN :prev_start AND :prev_end)                       AS prev_visits,
           COALESCE(SUM(v.total_amount) FILTER (WHERE v.t::date BETWEEN :prev_start AND :prev_end), 0) AS prev_spend,
           COUNT(v.t)                                                          AS all_visits,
           COALESCE(SUM(v.total_amount), 0)                                    AS all_spend,
           MIN(v.t)                                                            AS first_visit,
           MAX(v.t)                                                            AS last_visit,
           MAX(u.usual_gap)                                                    AS usual_gap
    FROM raw.customers c
    LEFT JOIN visits v ON v.id = c.source_id
    LEFT JOIN usual  u ON u.id = c.source_id
    GROUP BY 1, 2, 3
"""

# Customers per month, and how many of them bought for the first time that month
MONTHLY_SQL = f"""
    WITH visits AS (
        SELECT DISTINCT s.customer_source_id AS id, date_trunc('month', {SALE_TIME})::date AS month
        FROM raw.sales s
        WHERE s.customer_source_id IS NOT NULL
          AND {SALE_TIME}::date <= :end
          AND s.branch_source_id = ANY(:branch_ids)
    ),
    firsts AS (
        SELECT id, MIN(month) AS first_month FROM visits GROUP BY id
    )
    SELECT v.month,
           COUNT(*)                                          AS customers,
           COUNT(*) FILTER (WHERE fi.first_month = v.month) AS new
    FROM visits v
    JOIN firsts fi ON fi.id = v.id
    GROUP BY 1
    ORDER BY 1
"""

# Each customer's spend per week in the period, for the little trend lines
WEEKLY_SQL = f"""
    SELECT s.customer_source_id                AS id,
           date_trunc('week', {SALE_TIME})::date AS week,
           SUM(s.total_amount)                 AS spend
    FROM raw.sales s
    WHERE s.customer_source_id IS NOT NULL AND {WHERE}
    GROUP BY 1, 2
"""

# ===========================================================================
# Fetch and shape the numbers
# ===========================================================================
share = ask(SHARE_SQL).iloc[0]
share_before = ask(SHARE_SQL, f.prev_start, f.prev_end).iloc[0] if f.has_previous else None
people = ask(CUSTOMER_SQL)
people["type_name"] = people["type"].map(lambda v: TYPE_NAMES.get(v, str(v).title()))
people["last_visit"] = pd.to_datetime(people["last_visit"])
active = people[people["visits"] > 0].sort_values("spend", ascending=False)
if active.empty:
    st.info("No named customers bought in this period for this branch. Pick a longer period or another branch.")
    st.stop()

named_share = share["named_sales"] / share["sales"]
before_active = people[people["prev_visits"] > 0] if f.has_previous else people.iloc[0:0]
came_back = (before_active["visits"] > 0).mean() if len(before_active) else None
usual_gap = active["usual_gap"].median()

# "Gone quiet": far longer since their last visit than usual (and at least two weeks)
as_of = pd.Timestamp(f.end) + pd.Timedelta(hours=23, minutes=59)
people["days_away"] = (as_of - people["last_visit"]).dt.days
quiet = people[
    (people["all_visits"] >= 3)
    & (people["days_away"] >= 14)
    & (people["days_away"] >= 3 * people["usual_gap"].fillna(999))
].sort_values("all_spend", ascending=False)

# New vs returning customers per month. The first month of data is left out:
# everyone would look new in it.
months = ask(MONTHLY_SQL)
months["month"] = pd.to_datetime(months["month"])
first_month = months["month"].min()
last_whole = (pd.Timestamp(f.end) + pd.Timedelta(days=1)).to_period("M").start_time
months = months[(months["month"] > first_month) & (months["month"] < last_whole)].copy()
new_since = months.loc[months["new"] > 0, "month"].max() if len(months) else None

# ===========================================================================
# 1. The brief
# ===========================================================================
head = (
    f"Named customers made {ui.hl(f'{named_share:.0%}')} of sales {f.period_phrase}, "
    f"spending {ui.hl(kes_compact(share['named_revenue']))}."
)
parts = []
if came_back is not None:
    returned = "every one" if came_back >= 0.995 else f"{came_back:.0%}"
    parts.append(
        f"They're loyal: <strong>{returned}</strong> of the previous period's customers came back, "
        f"and the typical customer shops every <strong>{usual_gap:.0f} days</strong>."
    )
else:
    parts.append(f"The typical customer shops every <strong>{usual_gap:.0f} days</strong>.")
if len(months):
    if months["new"].iloc[-1] == 0 and new_since is not None:
        parts.append(f"But no new customers have been added since <strong>{new_since:%B}</strong>.")
    elif months["new"].iloc[-1] == 0:
        parts.append("But no new customers have been added in the months shown.")
    else:
        parts.append(f"<strong>{int(months['new'].iloc[-1])}</strong> new customers joined in {months['month'].iloc[-1]:%B}.")
if len(quiet):
    n = len(quiet)
    parts.append(f"<strong>{n}</strong> customer{'s have' if n > 1 else ' has'} gone quiet.")
st.html(ui.brief(head, " ".join(parts)))

# ===========================================================================
# 2. Headline numbers
# ===========================================================================
if share_before is not None and share_before["sales"]:
    points = (named_share - share_before["named_sales"] / share_before["sales"]) * 100
    share_delta = {"delta": signed_points(points), "way": direction(points / 100, flat=0.0005)}
else:
    share_delta = {}
prev_active = int((people["prev_visits"] > 0).sum()) if f.has_previous else 0
visits_now = active["visits"].sum() / len(active)
spend_now = active["spend"].sum() / len(active)
# the same measures for the previous period (None when there's nothing to compare)
visits_before = people["prev_visits"].sum() / prev_active if prev_active else None
spend_before = people["prev_spend"].sum() / prev_active if prev_active else None
st.html(
    ui.kpi_strip(
        [
            {
                "label": "Named customers' share",
                "value": f"{named_share:.0%}",
                "sub": f"of sales · {kes_compact(share['named_revenue'])}",
                **share_delta,
            },
            {
                "label": "Active customers",
                "value": f"{len(active):,}",
                "sub": f"of {len(people):,} on record",
                "change": pct_change(len(active), prev_active) if prev_active else None,
            },
            {
                "label": "Visits per customer",
                "value": f"{visits_now:.1f}",
                "sub": f"about every {usual_gap:.0f} days",
                "change": pct_change(visits_now, visits_before),
            },
            {
                "label": "Spend per customer",
                "value": kes_compact(spend_now),
                "sub": f"{kes(active['spend'].sum() / active['visits'].sum())} a visit",
                "change": pct_change(spend_now, spend_before),
            },
        ],
        compare_label=f.compare_label,
        spark_colour=t["violet"],
    )
)

# ===========================================================================
# 3. Customers month by month + who they are
# ===========================================================================
left, right = st.columns([1.3, 1], gap="medium")

with left, st.container(key="k_card_months"):
    sub = "Customers who bought each month: returning ones, and new ones buying for the first time."
    if first_month is not pd.NaT and len(months):
        sub += f" {first_month:%B} is left out because it's the first month of data, so everyone would look new."
    st.html(
        ui.card_head(
            "Customers month by month",
            sub,
            ui.legend([("Returning", t["violet_soft"], "bar"), ("New", t["violet"], "bar")]),
        )
    )
    if len(months) >= 1:
        months["label"] = months["month"].dt.strftime("%b %Y")
        months["returning"] = months["customers"] - months["new"]
        months["new_text"] = months["new"].map(lambda n: f"+{n} new" if n else "no new")
        long = pd.concat(
            [
                months.assign(part="Returning", value=months["returning"], part_order=0),
                months.assign(part="New", value=months["new"], part_order=1),
            ]
        )
        st.altair_chart(
            charts.stacked_columns(
                long,
                months.assign(total=months["customers"]),
                x="label",
                x_order=months["label"].tolist(),
                parts=["Returning", "New"],
                colours=[t["violet_soft"], t["violet"]],
                tooltip=[
                    alt.Tooltip("label:N", title="Month"),
                    alt.Tooltip("customers:Q", title="Customers", format=","),
                    alt.Tooltip("returning:Q", title="Returning", format=","),
                    alt.Tooltip("new:Q", title="New", format=","),
                ],
                label="new_text",
            ),
            theme=None,
            width="stretch",
        )
    else:
        st.html(ui.footnote("Not enough whole months yet to show."))

with right, st.container(key="k_card_types"):
    types = active.groupby("type_name").agg(
        customers=("id", "count"), spend=("spend", "sum"), visits=("visits", "sum")
    )
    types["share"] = types["spend"] / types["spend"].sum()
    types["basket"] = types["spend"] / types["visits"]
    types["visits_each"] = types["visits"] / types["customers"]
    types = types.sort_values("spend", ascending=False)
    spread = types["basket"].max() / types["basket"].min() - 1
    if spread < 0.1:
        sub = "The groups shop in much the same way: similar visits and similar baskets."
    else:
        big, small = types["basket"].idxmax(), types["basket"].idxmin()
        sub = f"<strong>{esc(big)}</strong> customers spend {spread:.0%} more a visit than <strong>{esc(small)}</strong> customers."
    rows = [
        {
            "name": f"{name} · {int(r['customers'])} customers",
            "share": r["share"],
            "detail": f"{kes_compact(r['spend'])} · {r['visits_each']:.1f} visits each · {kes(r['basket'])} a visit",
        }
        for name, r in types.iterrows()
    ]
    st.html(ui.card_head("Who they are", sub) + ui.compare_rows(rows))

# ===========================================================================
# 4. Gone quiet + how often they shop
# ===========================================================================
left, right = st.columns([1, 1], gap="medium")

with left, st.container(key="k_card_quiet"):
    if len(quiet):
        sub = (
            f"<strong>{len(quiet)}</strong> customer{'s' if len(quiet) > 1 else ''} haven't been back for at least "
            "three times as long as usual. Worth a call or a message, starting with the biggest spenders."
        )
        rows = [
            {
                "name": r["name"],
                "tag": r["type_name"],
                "meta": f"Usually every {r['usual_gap']:.0f} days · last seen {short_date(r['last_visit'])} "
                f"({int(r['days_away'])} days ago)",
                "value": kes_compact(r["all_spend"]),
                "note": "spent so far",
            }
            for _, r in quiet.head(6).iterrows()
        ]
        more = ""
        if len(quiet) > 6:
            more = f'<div class="k-more">And {len(quiet) - 6} more in the table at the bottom of the page.</div>'
        st.html(ui.card_head("Gone quiet", sub) + ui.list_rows(rows) + more)
    else:
        st.html(ui.card_head("Gone quiet", "Nobody has been away for much longer than usual. Every regular is still coming in."))

with right, st.container(key="k_card_frequency"):
    # group customers by how many times they came in during the period
    top = int(active["visits"].max())
    step = max(1, round(top / 10))
    edges = list(range(1, top + step + 1, step))
    labels = [f"{a}" if step == 1 else f"{a}–{a + step - 1}" for a in edges[:-1]]
    active_bins = pd.cut(active["visits"], bins=[e - 0.5 for e in edges], labels=labels)
    freq = active_bins.value_counts().reindex(labels, fill_value=0).rename_axis("visits").reset_index(name="customers")
    freq["top"] = freq["customers"] == freq["customers"].max()
    freq["label"] = freq["customers"].map(str)
    common = freq.loc[freq["top"], "visits"].iloc[0]
    st.html(
        ui.card_head(
            "How often they shop",
            f"Number of visits per customer {f.period_phrase}. Most came in <strong>{common} times</strong>.",
        )
    )
    st.altair_chart(
        charts.mini_columns(
            freq,
            x="visits",
            y="customers",
            x_order=labels,
            label="label",
            tooltip=[alt.Tooltip("visits:N", title="Visits"), alt.Tooltip("customers:Q", title="Customers")],
            height=270,
        ),
        theme=None,
        width="stretch",
    )
    st.html('<div class="k-list-meta" style="text-align:center">Visits in the period</div>')

# ===========================================================================
# 5. Every customer, as a sortable table
# ===========================================================================
with st.container(key="k_card_customers"):
    head_col, pick_col = st.columns([1.6, 1], vertical_alignment="bottom")
    with pick_col:
        choice = st.segmented_control(
            "Customer type",
            [ALL_TYPES, *TYPE_NAMES.values()],
            default=ALL_TYPES,
            required=True,
            key="customer_type",
            label_visibility="collapsed",
        )
    with head_col:
        st.html(
            ui.card_head(
                "Customer list",
                f"Every named customer who bought {f.period_phrase}, biggest spenders first. "
                "Click a column heading to sort, or use the search icon to find someone.",
            )
        )
    weekly = ask(WEEKLY_SQL)
    weekly["week"] = pd.to_datetime(weekly["week"])
    weekly = weekly[(weekly["week"] >= pd.Timestamp(f.start)) & (weekly["week"] + pd.Timedelta(days=6) <= pd.Timestamp(f.end))]
    weeks = sorted(weekly["week"].unique())
    by_week = weekly.pivot_table(index="id", columns="week", values="spend", aggfunc="sum").reindex(columns=weeks).fillna(0)

    table = active if choice == ALL_TYPES else active[active["type_name"] == choice]
    table = table.assign(
        basket=table["spend"] / table["visits"],
        trend=table["id"].map(lambda i: by_week.loc[i].tolist() if i in by_week.index else [0.0] * len(weeks)),
        quiet=table["id"].isin(quiet["id"]),
        last_seen=table["last_visit"].dt.date,
    )
    st.dataframe(
        table[["name", "type_name", "visits", "spend", "basket", "usual_gap", "last_seen", "quiet", "trend"]],
        hide_index=True,
        height=min(440, 38 + 35 * len(table) + 3),
        width="stretch",
        column_config={
            "name": st.column_config.TextColumn("Customer", width="medium"),
            "type_name": "Type",
            "visits": st.column_config.NumberColumn("Visits", format="%d"),
            "spend": st.column_config.NumberColumn("Spend (KES)", format="%,.0f"),
            "basket": st.column_config.NumberColumn("Per visit (KES)", format="%,.0f"),
            "usual_gap": st.column_config.NumberColumn("Usually every", format="%.0f days"),
            "last_seen": st.column_config.DateColumn("Last seen", format="D MMM YYYY"),
            "quiet": st.column_config.CheckboxColumn("Gone quiet"),
            "trend": st.column_config.LineChartColumn("Weekly spend", y_min=0, width="medium"),
        },
    )

st.html(
    ui.footnote(
        "Named customers are sales linked to a customer record. Walk-in sales without a name aren't counted "
        f"on this page except in the share of sales. Status as of {long_date(f.end)}."
    )
)
