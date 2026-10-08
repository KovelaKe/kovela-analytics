"""Sales overview: how the business is doing, where the money comes from, and what changed."""

import functools
from html import escape as esc

import altair as alt
import pandas as pd
import streamlit as st

from helpers import charts, client
from helpers import components as ui
from helpers.filters import ALL, page_top, reset_branch_chart
from helpers.format import direction, kes, kes_compact, long_date, pct_change, short_date, signed_pct
from helpers.sql import IN_PERIOD, SALE_TIME, WHERE, make_ask
from helpers.theme import tokens

t = tokens()
conn = st.connection("kovela", type="sql")  # login details come from .streamlit/secrets.toml

f = page_top(conn, "Sales overview")
ask = make_ask(conn, f)

# ===========================================================================
# The questions this page asks the database
# ===========================================================================
KPI_SQL = f"""
    WITH picked AS (
        SELECT s.source_id, s.total_amount
        FROM raw.sales s
        WHERE {WHERE}
    ),
    items AS (
        SELECT SUM(i.net_amount - i.quantity * i.unit_cost) AS profit,
               COUNT(*)                                     AS lines
        FROM raw.sale_items i
        JOIN picked p ON p.source_id = i.sale_source_id
    )
    SELECT COALESCE(SUM(p.total_amount), 0)        AS revenue,
           COUNT(*)                                AS sales,
           COALESCE(AVG(p.total_amount), 0)        AS basket,
           (SELECT COALESCE(profit, 0) FROM items) AS profit,
           (SELECT lines FROM items)               AS lines
    FROM picked p
"""

# One row per day/week/month. :shift moves the previous period forward so it lines up.
TREND_SQL = f"""
    WITH picked AS (
        SELECT s.source_id, s.total_amount,
               date_trunc(:grain, {SALE_TIME} + make_interval(days => :shift))::date AS period
        FROM raw.sales s
        WHERE {WHERE}
    ),
    profit AS (
        SELECT p.period, SUM(i.net_amount - i.quantity * i.unit_cost) AS profit
        FROM raw.sale_items i
        JOIN picked p ON p.source_id = i.sale_source_id
        GROUP BY p.period
    )
    SELECT p.period,
           SUM(p.total_amount) AS revenue,
           MAX(pr.profit)      AS profit,
           COUNT(*)            AS sales,
           AVG(p.total_amount) AS basket
    FROM picked p
    JOIN profit pr ON pr.period = p.period
    GROUP BY p.period
    ORDER BY p.period
"""

# Every branch, this period and the previous one (ignores the branch picker on purpose)
BRANCH_SQL = f"""
    WITH cur AS (
        SELECT s.branch_source_id AS id,
               SUM(s.total_amount) AS revenue,
               COUNT(*)            AS sales,
               AVG(s.total_amount) AS basket
        FROM raw.sales s
        WHERE {IN_PERIOD}
        GROUP BY 1
    ),
    prev AS (
        SELECT s.branch_source_id AS id, SUM(s.total_amount) AS prev_revenue
        FROM raw.sales s
        WHERE {SALE_TIME}::date BETWEEN :prev_start AND :prev_end
        GROUP BY 1
    ),
    margin AS (
        SELECT s.branch_source_id AS id,
               SUM(i.net_amount - i.quantity * i.unit_cost) / NULLIF(SUM(i.net_amount), 0) AS margin
        FROM raw.sale_items i
        JOIN raw.sales s ON s.source_id = i.sale_source_id
        WHERE {IN_PERIOD}
        GROUP BY 1
    )
    SELECT b.branch_name             AS branch,
           COALESCE(cur.revenue, 0) AS revenue,
           COALESCE(cur.sales, 0)   AS sales,
           cur.basket,
           prev.prev_revenue,
           margin.margin
    FROM raw.branches b
    LEFT JOIN cur    ON cur.id    = b.source_id
    LEFT JOIN prev   ON prev.id   = b.source_id
    LEFT JOIN margin ON margin.id = b.source_id
"""

PAYMENT_SQL = f"""
    SELECT s.payment_method    AS method,
           SUM(s.total_amount) AS revenue,
           COUNT(*)            AS sales
    FROM raw.sales s
    WHERE {WHERE}
    GROUP BY 1
"""

WEEKDAY_SQL = f"""
    SELECT EXTRACT(ISODOW FROM {SALE_TIME})::int AS weekday,
           SUM(s.total_amount)                   AS revenue,
           COUNT(*)                              AS sales
    FROM raw.sales s
    WHERE {WHERE}
    GROUP BY 1
"""

HOUR_SQL = f"""
    SELECT EXTRACT(HOUR FROM {SALE_TIME})::int AS hour,
           COUNT(*)                            AS sales
    FROM raw.sales s
    WHERE {WHERE}
    GROUP BY 1
"""


def series(grain, previous=False):
    if previous:
        df = ask(TREND_SQL, f.prev_start, f.prev_end, grain=grain, shift=f.days)
    else:
        df = ask(TREND_SQL, grain=grain, shift=0)
    df["period"] = pd.to_datetime(df["period"])
    return df


def complete_only(df, grain):
    """Drop weeks or months cut off by the date range - they'd look like a sudden drop."""
    ends = {
        "day": df["period"],
        "week": df["period"] + pd.Timedelta(days=6),
        "month": df["period"] + pd.offsets.MonthEnd(0),
    }[grain]
    keep = (df["period"] >= pd.Timestamp(f.start)) & (ends <= pd.Timestamp(f.end))
    return df[keep].reset_index(drop=True) if keep.sum() >= 2 else df


# ===========================================================================
# Fetch the numbers
# ===========================================================================
now = ask(KPI_SQL).iloc[0]
if now["sales"] == 0:
    st.info("No sales in this period for this branch. Pick a longer period or another branch.")
    st.stop()
before = ask(KPI_SQL, f.prev_start, f.prev_end).iloc[0] if f.has_previous else None


def change(column):
    return pct_change(now[column], before[column]) if before is not None else None


weekly = complete_only(series("week"), "week")

branches = ask(BRANCH_SQL)
branches["branch"] = branches["branch"].map(client.short_branch)
branches["share"] = branches["revenue"] / branches["revenue"].sum()
branches["growth"] = branches["revenue"] / branches["prev_revenue"] - 1 if f.has_previous else float("nan")


# ===========================================================================
# 1. The brief: what an analyst would tell the owner first
# ===========================================================================
def driver_sentence():
    """Did revenue move because of more/fewer sales, or bigger/smaller baskets?"""
    sales_ch, basket_ch = change("sales"), change("basket")

    def phrase(x):
        if abs(x) < 0.015:
            return f"held steady ({signed_pct(x)})"
        return f"{'rose' if x > 0 else 'fell'} ({signed_pct(x)})"

    noun = "growth" if change("revenue") > 0 else "drop"
    if abs(sales_ch) >= abs(basket_ch):
        more = "more" if sales_ch > 0 else "fewer"
        return f"The {noun} came from {more} sales (<strong>{signed_pct(sales_ch)}</strong>); the average basket {phrase(basket_ch)}."
    bigger = "bigger" if basket_ch > 0 else "smaller"
    return f"The {noun} came from {bigger} baskets (<strong>{signed_pct(basket_ch)}</strong>); the number of sales {phrase(sales_ch)}."


def build_brief():
    if before is not None:
        who = "Revenue" if f.branch == ALL else esc(f.branch)
        rev_ch = change("revenue")
        way = direction(rev_ch)
        if way == "flat":
            head = f"{who} held steady at {ui.hl(kes(now['revenue']))}, level with the {f.compare_label}."
        else:
            verb = "is up" if way == "up" else "is down"
            head = f"{who} {verb} {ui.hl(f'{abs(rev_ch):.1%}')} on the {f.compare_label}, at {ui.hl(kes(now['revenue']))}."

        parts = [driver_sentence()] if way != "flat" else []
        grown = branches.dropna(subset=["growth"])
        if f.branch == ALL and len(grown) >= 2:
            fast = grown.loc[grown["growth"].idxmax()]
            slow = grown.loc[grown["growth"].idxmin()]
            largest = branches.loc[branches["revenue"].idxmax(), "branch"]
            note = ", your largest branch," if slow["branch"] == largest else ""
            slow_verb = "grew slowest" if slow["growth"] >= 0 else "shrank"
            parts.append(
                f"<strong>{esc(fast['branch'])}</strong> grew fastest ({signed_pct(fast['growth'])}); "
                f"<strong>{esc(slow['branch'])}</strong>{note} {slow_verb} ({signed_pct(slow['growth'])})."
            )
        elif f.branch != ALL and len(grown) >= 2:
            row = branches[branches["branch"] == f.branch].iloc[0]
            rank = int(grown["growth"].rank(ascending=False)[row.name])
            place = {1: "the fastest", len(grown): "the slowest"}.get(
                rank, f"the {['', '', 'second', 'third', 'fourth'][min(rank, 4)]}-fastest"
            )
            parts.insert(0, f"That's {place} growth of your {len(grown)} branches, and {row['share']:.0%} of the chain's revenue.")
        return ui.brief(head, " ".join(parts))

    # No earlier period to compare with: describe the period itself
    name = esc(client.NAME) if f.branch == ALL else esc(f.branch)
    head = f"{name} took {ui.hl(kes(now['revenue']))} between {short_date(f.start)} and {long_date(f.end)}."
    parts = []
    months = complete_only(series("month"), "month")
    if len(months) >= 2:
        first, last = months.iloc[0], months.iloc[-1]
        growth = last["revenue"] / first["revenue"] - 1
        parts.append(
            f"Monthly revenue {'grew' if growth > 0 else 'fell'} {ui.hl(f'{abs(growth):.0%}')}, from "
            f"<strong>{kes(first['revenue'])}</strong> in {first['period']:%B} to "
            f"<strong>{kes(last['revenue'])}</strong> in {last['period']:%B}."
        )
    if f.branch == ALL:
        largest = branches.loc[branches["revenue"].idxmax()]
        parts.append(f"<strong>{esc(largest['branch'])}</strong> is the largest branch, with {largest['share']:.0%} of revenue.")
    else:
        share = branches.loc[branches["branch"] == f.branch, "share"].iloc[0]
        parts.append(f"That's {share:.0%} of the chain's revenue.")
    return ui.brief(head, " ".join(parts))


st.html(build_brief())

# ===========================================================================
# 2. Headline numbers
# ===========================================================================
st.html(
    ui.kpi_strip(
        [
            {
                "label": "Revenue",
                "value": kes_compact(now["revenue"]),
                "sub": f"{kes_compact(now['revenue'] / f.days)} a day",
                "change": change("revenue"),
                "spark": weekly["revenue"].tolist(),
            },
            {
                "label": "Gross profit",
                "value": kes_compact(now["profit"]),
                "sub": f"{now['profit'] / now['revenue']:.1%} margin",
                "change": change("profit"),
                "spark": weekly["profit"].tolist(),
            },
            {
                "label": "Number of sales",
                "value": f"{int(now['sales']):,}",
                "sub": f"{now['sales'] / f.days:,.0f} a day",
                "change": change("sales"),
                "spark": weekly["sales"].tolist(),
            },
            {
                "label": "Average basket",
                "value": kes(now["basket"]),
                "sub": f"{now['lines'] / now['sales']:.1f} items per sale",
                "change": change("basket"),
                "spark": weekly["basket"].tolist(),
            },
        ],
        compare_label=f.compare_label if f.has_previous else "No earlier period to compare",
        spark_colour=t["violet"],
    )
)

# ===========================================================================
# 3. Trend: this period against the previous one
# ===========================================================================
METRICS = {
    # name shown: (column, axis format, how to write one value, unit note)
    "Revenue": ("revenue", "~s", kes_compact, "Revenue in KES"),
    "Gross profit": ("profit", "~s", kes_compact, "Gross profit in KES"),
    "Sales": ("sales", ",.0f", lambda v: f"{v:,.0f} sales", "Number of sales"),
    "Avg basket": ("basket", ",.0f", kes, "Average spend per sale, in KES"),
}

with st.container(key="k_card_trend"):
    title_col, control_col = st.columns([1, 1.05], vertical_alignment="top")
    with control_col:
        with st.container(horizontal=True, horizontal_alignment="right", gap="small"):
            metric = st.pills(
                "Measure", list(METRICS), default="Revenue", required=True, key="metric", label_visibility="collapsed"
            )
            grain_name = st.segmented_control(
                "Group by", ["Day", "Week", "Month"], default="Week", required=True, key="grain", label_visibility="collapsed"
            )
    column, y_format, write, unit = METRICS[metric]

    # A 30-day period has no whole months to show, so drop to weeks (or days) when needed
    chosen = grain_name.lower()
    for grain in ["month", "week", "day"][["month", "week", "day"].index(chosen):]:
        current = complete_only(series(grain), grain)
        if len(current) >= 3 or grain == "day":
            break
    grain_name = grain.title()
    long = current.assign(series="This period", value=current[column])[["period", "series", "value"]]
    wide = current[["period"]].assign(this=current[column].values)
    if f.has_previous:
        prev = series(grain, previous=True)
        prev = prev[prev["period"].isin(current["period"])]
        long = pd.concat([long, prev.assign(series="Previous period", value=prev[column])[["period", "series", "value"]]])
        wide = wide.merge(prev[["period", column]].rename(columns={column: "prev"}), on="period", how="left")

    when_format = {"day": "%a %d %b", "week": "Week of %d %b", "month": "%B %Y"}[grain]
    wide["when"] = wide["period"].dt.strftime(when_format)
    wide["this_text"] = wide["this"].map(write)
    tooltip = [alt.Tooltip("when:N", title=grain_name), alt.Tooltip("this_text:N", title="This period")]
    if f.has_previous:
        wide["prev_text"] = wide["prev"].map(lambda v: write(v) if pd.notna(v) else "–")
        wide["change_text"] = (wide["this"] / wide["prev"] - 1).map(lambda v: signed_pct(v) if pd.notna(v) else "–")
        tooltip += [alt.Tooltip("prev_text:N", title="Previous period"), alt.Tooltip("change_text:N", title="Change")]

    with title_col:
        sub = f"{unit}, one point per {grain}."
        if grain != chosen:
            sub = f"{unit}, one point per {grain} (the period is too short for whole {chosen}s)."
        key_items = [("This period", t["violet"], "line")]
        if f.has_previous:
            sub += f" The grey line is the {f.compare_label}, lined up {grain} by {grain}."
            key_items.append(("Previous period", t["ghost"], "thin"))
        st.html(ui.card_head(f"{metric} by {grain}", sub, ui.legend(key_items)))

    st.altair_chart(
        charts.comparison_line(
            long,
            wide,
            y_format=y_format,
            x_format={"day": "%d %b", "week": "%d %b", "month": "%b"}[grain],
            tooltip=tooltip,
            end_label=write(current[column].iloc[-1]),
        ),
        theme=None,
        width="stretch",
    )

# ===========================================================================
# 4. Branches (click to focus) and payment methods
# ===========================================================================
left, right = st.columns([1.2, 1], gap="medium")

with left, st.container(key="k_card_branches"):
    key_items = [("This period", t["violet"], "bar")]
    if f.has_previous:
        key_items.append(("Previous period", t["ink"], "tick"))
    head_col, button_col = st.columns([3, 1], vertical_alignment="top")
    with head_col:
        st.html(ui.card_head("Branches", "Click a branch to focus the whole page on it.", ui.legend(key_items)))
    with button_col:
        if f.branch != ALL:

            def show_all():
                st.session_state["branch"] = ALL
                reset_branch_chart()

            st.button("Show all", on_click=show_all, icon=":material/close:", type="tertiary")

    chart_data = branches.sort_values("revenue", ascending=False).copy()
    chart_data["amount"] = chart_data["revenue"].map(kes)
    chart_data["focus"] = (f.branch == ALL) | (chart_data["branch"] == f.branch)
    chart_data["share_text"] = chart_data["share"].map("{:.0%}".format)
    chart_data["margin_text"] = chart_data["margin"].map(lambda v: f"{v:.1%}" if pd.notna(v) else "–")
    chart_data["basket_text"] = chart_data["basket"].map(lambda v: kes(v) if pd.notna(v) else "–")
    tooltip = [
        alt.Tooltip("branch:N", title="Branch"),
        alt.Tooltip("amount:N", title="Revenue"),
        alt.Tooltip("share_text:N", title="Share of chain"),
        alt.Tooltip("sales:Q", title="Sales", format=","),
        alt.Tooltip("basket_text:N", title="Average basket"),
        alt.Tooltip("margin_text:N", title="Gross margin"),
    ]
    if f.has_previous:
        chart_data["label_x"] = chart_data[["revenue", "prev_revenue"]].max(axis=1)
        chart_data["prev_text"] = chart_data["prev_revenue"].map(kes)
        chart_data["growth_label"] = chart_data["growth"].map(lambda g: f"{'↑' if g >= 0 else '↓'} {signed_pct(g)}")
        tooltip[2:2] = [alt.Tooltip("prev_text:N", title="Previous period"), alt.Tooltip("growth_label:N", title="Growth")]
    else:
        chart_data["label_x"] = chart_data["revenue"]

    def pick_branch(key):
        picked = st.session_state[key].selection.get("pick") or []
        st.session_state["branch"] = picked[0]["branch"] if picked else ALL

    chart_key = f"branch_chart_{st.session_state.get('branch_chart_round', 0)}"
    st.altair_chart(
        charts.branch_bullets(chart_data, f.has_previous, tooltip),
        theme=None,
        width="stretch",
        key=chart_key,
        on_select=functools.partial(pick_branch, chart_key),
        selection_mode="pick",
    )

with right, st.container(key="k_card_payments"):
    pay = ask(PAYMENT_SQL)
    # names and "paid now / paid later" groups come from client.toml
    pay["name"] = pay["method"].map(lambda m: client.payment(m)[0])
    pay["group"] = pay["method"].map(lambda m: client.payment(m)[1])
    pay["share"] = pay["revenue"] / pay["revenue"].sum()
    pay = pay.sort_values(["group", "revenue"], ascending=[False, False])  # 'now' before 'later'
    later = pay.loc[pay["group"] == "later"]

    st.html(
        ui.card_head(
            "How customers pay",
            f"<strong>{later['share'].sum():.0%}</strong> of revenue ({kes_compact(later['revenue'].sum())}) "
            "came through insurance or credit: money that arrives after the sale, not at the till.",
        )
        + ui.payment_strip(
            [
                {"name": r["name"], "group": r["group"], "share": r["share"], "amount": kes_compact(r["revenue"])}
                for _, r in pay.iterrows()
            ],
            now_share=1 - later["share"].sum(),
            later_share=later["share"].sum(),
        )
    )

# ===========================================================================
# 5. When people buy
# ===========================================================================
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
OPEN_HOURS = client.OPEN_HOURS  # trading hours, from client.toml
open_text = f"{OPEN_HOURS.start:02d}:00 to {OPEN_HOURS.stop:02d}:00"

week = ask(WEEKDAY_SQL)
# average per trading day: divide by how many Mondays, Tuesdays... the period has
weekday_count = pd.Series(pd.date_range(f.start, f.end).dayofweek + 1).value_counts()
week["day"] = week["weekday"].map(dict(enumerate(DAYS, start=1)))
week["per_day"] = week["revenue"] / week["weekday"].map(weekday_count)
week["top"] = week["per_day"] == week["per_day"].max()
week["per_day_text"] = week["per_day"].map(kes_compact)

hours = ask(HOUR_SQL)
outside = int(hours.loc[~hours["hour"].isin(OPEN_HOURS), "sales"].sum())
hours = hours[hours["hour"].isin(OPEN_HOURS)].copy()
hours["time"] = hours["hour"].map("{:02d}:00".format)
hours["per_day"] = hours["sales"] / f.days
hours["top"] = hours["per_day"] == hours["per_day"].max()
hours["per_day_text"] = hours["per_day"].map(lambda v: f"{v:.1f}" if v < 10 else f"{v:.0f}")


def rhythm_sentence():
    busy, quiet = week.loc[week["per_day"].idxmax()], week.loc[week["per_day"].idxmin()]
    spread = busy["per_day"] / quiet["per_day"] - 1
    if spread < 0.10:
        text = (
            f"Trade is steady through the week: the busiest day ({busy['day']}, {kes_compact(busy['per_day'])}) "
            f"is only {spread:.0%} above the quietest ({quiet['day']})."
        )
    else:
        text = f"<strong>{busy['day']}</strong> is the busiest day, {spread:.0%} above {quiet['day']}."
    lo, hi = hours["per_day"].min(), hours["per_day"].max()
    if hi / lo - 1 < 0.15:
        fmt = (lambda v: f"{v:.1f}") if hi < 10 else (lambda v: f"{v:.0f}")
        text += f" Hours are just as even: each hour from {open_text} brings {fmt(lo)}–{fmt(hi)} sales."
    else:
        peak = hours.loc[hours["per_day"].idxmax()]
        text += f" The busiest hour starts at <strong>{peak['time']}</strong>."
    return text


with st.container(key="k_card_rhythm"):
    st.html(ui.card_head("When people buy", rhythm_sentence()))
    day_col, hour_col = st.columns([1, 1.5], gap="large")
    with day_col:
        st.html('<div class="k-mini-title">Revenue on an average day</div>')
        st.altair_chart(
            charts.mini_columns(
                week,
                x="day",
                y="per_day",
                x_order=DAYS,
                label="per_day_text",
                tooltip=[alt.Tooltip("day:N", title="Day"), alt.Tooltip("per_day_text:N", title="Average revenue")],
            ),
            theme=None,
            width="stretch",
        )
    with hour_col:
        st.html('<div class="k-mini-title">Sales per hour on an average day</div>')
        st.altair_chart(
            charts.mini_columns(
                hours,
                x="time",
                y="per_day",
                x_order=[f"{h:02d}:00" for h in OPEN_HOURS],
                label="per_day_text",
                tooltip=[alt.Tooltip("time:N", title="Hour starting"), alt.Tooltip("per_day_text:N", title="Average sales")],
            ),
            theme=None,
            width="stretch",
        )

# ===========================================================================
# 6. The numbers behind the charts, for anyone who prefers a table
# ===========================================================================
with st.expander("Numbers behind these charts"):
    tab_trend, tab_branches, tab_pay, tab_week, tab_hours = st.tabs(
        ["Trend", "Branches", "Payments", "Weekdays", "Hours"]
    )
    with tab_trend:
        table = wide[["when", "this"] + (["prev"] if f.has_previous else [])]
        st.dataframe(
            table,
            hide_index=True,
            column_config={
                "when": grain_name,
                "this": st.column_config.NumberColumn(f"{metric} - this period", format="%,.0f"),
                "prev": st.column_config.NumberColumn(f"{metric} - previous period", format="%,.0f"),
            },
        )
    with tab_branches:
        st.dataframe(
            branches[["branch", "revenue", "prev_revenue", "growth", "share", "sales", "basket", "margin"]],
            hide_index=True,
            column_config={
                "branch": "Branch",
                "revenue": st.column_config.NumberColumn("Revenue (KES)", format="%,.0f"),
                "prev_revenue": st.column_config.NumberColumn("Previous period (KES)", format="%,.0f"),
                "growth": st.column_config.NumberColumn("Growth", format="percent"),
                "share": st.column_config.NumberColumn("Share", format="percent"),
                "sales": st.column_config.NumberColumn("Sales", format="%,d"),
                "basket": st.column_config.NumberColumn("Avg basket (KES)", format="%,.0f"),
                "margin": st.column_config.NumberColumn("Gross margin", format="percent"),
            },
        )
    with tab_pay:
        st.dataframe(
            pay[["name", "revenue", "share", "sales"]],
            hide_index=True,
            column_config={
                "name": "Payment method",
                "revenue": st.column_config.NumberColumn("Revenue (KES)", format="%,.0f"),
                "share": st.column_config.NumberColumn("Share", format="percent"),
                "sales": st.column_config.NumberColumn("Sales", format="%,d"),
            },
        )
    with tab_week:
        st.dataframe(
            week.sort_values("weekday")[["day", "per_day", "sales"]],
            hide_index=True,
            column_config={
                "day": "Day",
                "per_day": st.column_config.NumberColumn("Revenue on an average day (KES)", format="%,.0f"),
                "sales": st.column_config.NumberColumn("Total sales in period", format="%,d"),
            },
        )
    with tab_hours:
        st.dataframe(
            hours[["time", "per_day", "sales"]],
            hide_index=True,
            column_config={
                "time": "Hour starting",
                "per_day": st.column_config.NumberColumn("Sales on an average day", format="%.1f"),
                "sales": st.column_config.NumberColumn("Total sales in period", format="%,d"),
            },
        )

note = f"Data from {long_date(f.first_day)} to {long_date(f.last_day)}. Times are shop local time. {client.demo_note()}"
if outside:
    note += f" {outside} sale{'s' if outside > 1 else ''} recorded outside opening hours {'are' if outside > 1 else 'is'} left out of the hourly chart."
st.html(ui.footnote(note))
