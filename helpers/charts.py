"""Kovela chart styles. Every chart in the app is built here so they all match."""

import altair as alt
import pandas as pd

from helpers.theme import TEXT_FONT, tokens


def style(chart):
    """Fonts, colours and quiet axes shared by every chart."""
    t = tokens()
    return (
        chart.configure(background="transparent", font=TEXT_FONT, padding={"top": 6, "left": 0, "right": 0, "bottom": 0})
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=t["muted"],
            labelFont=TEXT_FONT,
            labelFontSize=11,
            labelPadding=8,
            titleColor=t["muted"],
            titleFont=TEXT_FONT,
            titleFontSize=11,
            titleFontWeight=500,
            gridColor=t["grid"],
            domain=False,
            ticks=False,
        )
        .configure_text(font=TEXT_FONT)
    )


def comparison_line(long, wide, y_format, x_format, tooltip, end_label, height=290, x_ticks=7):
    """This period (violet) against the previous period (grey), with a hover guide.

    long: one row per period per series (columns: period, series, value)
    wide: one row per period, used for the tooltip
    """
    t = tokens()
    series = ["This period", "Previous period"]
    hover = alt.selection_point(fields=["period"], nearest=True, on="pointerover", clear="pointerout", empty=False)

    x = alt.X(
        "period:T",
        title=None,
        axis=alt.Axis(format=x_format, labelAngle=0, tickCount=x_ticks, labelOverlap=True, grid=False, domain=True, domainColor=t["line"]),
    )
    y = alt.Y(
        "value:Q",
        title=None,
        axis=alt.Axis(format=y_format, tickCount=4, grid=True),
        scale=alt.Scale(zero=False, nice=True),
    )
    colour = alt.Color("series:N", scale=alt.Scale(domain=series, range=[t["violet"], t["ghost"]]), legend=None)
    width = alt.StrokeWidth("series:N", scale=alt.Scale(domain=series, range=[2.5, 1.5]), legend=None)

    lines = alt.Chart(long).mark_line(strokeCap="round", strokeJoin="round").encode(x=x, y=y, color=colour, strokeWidth=width)
    dots = (
        alt.Chart(long)
        .mark_circle(size=64, stroke=t["card"], strokeWidth=2, opacity=1)
        .encode(x=x, y=y, color=colour, opacity=alt.condition(hover, alt.value(1), alt.value(0)))
    )
    guide = (
        alt.Chart(wide)
        .mark_rule(color=t["muted"], strokeWidth=1)
        .encode(x="period:T", opacity=alt.condition(hover, alt.value(0.5), alt.value(0)), tooltip=tooltip)
        .add_params(hover)
    )
    latest = long[long["series"] == "This period"].tail(1).assign(label=end_label)
    end_dot = alt.Chart(latest).mark_circle(size=72, color=t["violet"], stroke=t["card"], strokeWidth=2, opacity=1).encode(x=x, y=y)
    end_text = (
        alt.Chart(latest)
        .mark_text(align="left", dx=10, fontWeight=600, fontSize=12, color=t["ink"])
        .encode(x=x, y=y, text="label:N")
    )
    chart = (lines + guide + dots + end_dot + end_text).properties(height=height)
    # leave room on the right for the label on the latest point
    return style(chart).properties(padding={"top": 6, "left": 0, "right": 70, "bottom": 0})


def branch_bullets(df, has_previous, tooltip):
    """One bar per branch (this period) with a tick for the previous period.

    df columns: branch, revenue, prev_revenue, label_x, amount, growth, growth_label, focus
    Clicking a bar selects that branch (selection name: 'pick').
    """
    t = tokens()
    top = float(df["revenue"].max())
    if has_previous:
        top = max(top, float(df["prev_revenue"].max()))
    right_edge = top * (1.8 if has_previous else 1.3)  # room for the labels, even on a phone

    pick = alt.selection_point(name="pick", fields=["branch"], on="click")
    hover = alt.selection_point(fields=["branch"], on="pointerover", clear="pointerout", empty=False)
    scale = alt.Scale(domain=[0, right_edge], nice=False)
    base = alt.Chart(df).encode(
        y=alt.Y(
            "branch:N",
            sort=alt.EncodingSortField("revenue", order="descending"),
            title=None,
            axis=alt.Axis(labelFontSize=13, labelColor=t["ink"], labelFontWeight=500, labelPadding=14),
        ),
        tooltip=tooltip,
    )
    bars = base.mark_bar(size=18, cornerRadiusEnd=4, cursor="pointer").encode(
        x=alt.X("revenue:Q", title=None, axis=None, scale=scale),
        color=alt.condition("datum.focus", alt.value(t["violet"]), alt.value(t["violet_soft"])),
        opacity=alt.condition(hover, alt.value(0.82), alt.value(1)),
    ).add_params(pick, hover)
    amount = base.mark_text(align="left", dx=10, fontSize=12, color=t["ink2"]).encode(
        x=alt.X("label_x:Q", scale=scale), text="amount:N"
    )
    layers = [bars, amount]
    if has_previous:
        ticks = base.mark_tick(thickness=2, size=30, color=t["ink"], opacity=0.85).encode(
            x=alt.X("prev_revenue:Q", scale=scale)
        )
        growth = base.mark_text(align="right", fontSize=12.5, fontWeight=600).encode(
            x=alt.datum(right_edge, scale=scale),
            text="growth_label:N",
            color=alt.condition("datum.growth >= 0", alt.value(t["up"]), alt.value(t["down"])),
        )
        layers += [ticks, growth]
    return style(alt.layer(*layers).properties(height=alt.Step(48)))


def mini_columns(df, x, y, x_order, tooltip, label=None, height=130):
    """Small columns with the biggest one picked out (df needs a boolean 'top' column)."""
    t = tokens()
    hover = alt.selection_point(fields=[x], on="pointerover", clear="pointerout", empty=False)
    base = alt.Chart(df).encode(
        x=alt.X(f"{x}:N", sort=x_order, title=None, axis=alt.Axis(labelAngle=0, labelFontSize=10.5, labelPadding=6, labelOverlap=True)),
        y=alt.Y(f"{y}:Q", title=None, axis=None, scale=alt.Scale(zero=True)),
        tooltip=tooltip,
    )
    bars = base.mark_bar(size=16, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        color=alt.condition("datum.top", alt.value(t["violet"]), alt.value(t["violet_soft"])),
        opacity=alt.condition(hover, alt.value(0.8), alt.value(1)),
    ).add_params(hover)
    layers = [bars]
    if label:
        layers.append(
            base.transform_filter("datum.top")
            .mark_text(dy=-8, fontSize=11, fontWeight=600, color=t["ink"])
            .encode(text=f"{label}:N")
        )
    return style(alt.layer(*layers).properties(height=height))


def profit_bars(long, wide, tooltip):
    """Categories: the whole bar is revenue, the violet part is profit. Click a bar to pick a category.

    long: two rows per category (part = 'Profit' or 'Cost of stock', amount, part_order, focus)
    wide: one row per category (category, revenue, profit, margin_text, profit_text, focus)
    """
    t = tokens()
    # bars stop 132px short of the right edge, leaving room for the two text columns
    scale = alt.Scale(domain=[0, float(wide["revenue"].max())], range=[0, {"expr": "width - 132"}], nice=False)
    order = wide.sort_values("profit", ascending=False)["category"].tolist()
    y = alt.Y(
        "category:N",
        sort=order,
        title=None,
        axis=alt.Axis(labelFontSize=12.5, labelColor=t["ink"], labelFontWeight=500, labelPadding=12, labelLimit=180),
    )
    fade = alt.condition("datum.focus", alt.value(1), alt.value(0.3))
    pick = alt.selection_point(name="pick", fields=["category"], on="click")
    bars = (
        alt.Chart(long)
        .mark_bar(size=16, cursor="pointer", stroke=t["card"], strokeWidth=2)
        .encode(
            y=y,
            x=alt.X("amount:Q", stack="zero", scale=scale, axis=None),
            color=alt.Color(
                "part:N",
                scale=alt.Scale(domain=["Profit", "Cost of stock"], range=[t["violet"], t["violet_soft"]]),
                legend=None,
            ),
            order=alt.Order("part_order:Q"),
            opacity=fade,
            tooltip=tooltip,
        )
        .add_params(pick)
    )
    # two fixed columns on the right: profit (bold), then margin
    profit = (
        alt.Chart(wide)
        .mark_text(align="right", fontSize=12.5, fontWeight=600, color=t["ink"])
        .encode(y=y, x=alt.value({"expr": "width - 52"}), text="profit_text:N", opacity=fade)
    )
    margin = (
        alt.Chart(wide)
        .mark_text(align="right", fontSize=12, color=t["ink2"])
        .encode(y=y, x=alt.value({"expr": "width"}), text="margin_text:N", opacity=fade)
    )
    return style(alt.layer(bars, margin, profit).properties(height=alt.Step(36)))


def product_map(df, mid_revenue, mid_margin, tooltip, height=340):
    """Every product: revenue across (log scale) against margin up. Lines mark the middle product.

    df columns: product, revenue, margin, focus (bool), plus the tooltip fields
    """
    t = tokens()
    lo, hi = float(df["revenue"].min()) * 0.7, float(df["revenue"].max()) * 1.45
    m_lo, m_hi = float(df["margin"].min()) - 0.025, float(df["margin"].max()) + 0.035
    x_scale = alt.Scale(type="log", domain=[lo, hi], nice=False)
    y_scale = alt.Scale(domain=[m_lo, m_hi], nice=False)
    ticks = [v for v in (1e3, 3e3, 1e4, 3e4, 1e5, 3e5, 1e6, 3e6, 1e7) if lo <= v <= hi]
    x = alt.X(
        "revenue:Q",
        scale=x_scale,
        title="Revenue in KES",
        axis=alt.Axis(values=ticks, format="~s", grid=False, domain=True, domainColor=t["line"]),
    )
    y = alt.Y("margin:Q", scale=y_scale, title="Gross margin", axis=alt.Axis(format=".0%", tickCount=5, grid=True))

    hover = alt.selection_point(fields=["product"], nearest=True, on="pointerover", clear="pointerout", empty=False)
    points = (
        alt.Chart(df)
        .mark_circle(stroke=t["card"], strokeWidth=1.5, opacity=0.92)
        .encode(
            x=x,
            y=y,
            color=alt.condition("datum.focus", alt.value(t["violet"]), alt.value(t["violet_soft"])),
            size=alt.condition(hover, alt.value(170), alt.value(70)),
            order=alt.Order("focus:N"),
            tooltip=tooltip,
        )
        .add_params(hover)
    )
    name = (
        alt.Chart(df)
        .mark_text(align="left", dx=10, dy=-10, fontSize=12, fontWeight=600, color=t["ink"])
        .encode(x=x, y=y, text="product:N")
        .transform_filter(hover)
    )
    guides = alt.Chart(pd.DataFrame({"r": [mid_revenue], "m": [mid_margin]}))
    v_rule = guides.mark_rule(color=t["muted"], strokeWidth=1, opacity=0.5).encode(x=alt.X("r:Q", scale=x_scale))
    h_rule = guides.mark_rule(color=t["muted"], strokeWidth=1, opacity=0.5).encode(y=alt.Y("m:Q", scale=y_scale))

    corners = []
    for text, at_x, at_y, align, baseline, dx, dy in [
        ("Small sellers, good margin", lo, m_hi, "left", "top", 6, 4),
        ("Big sellers, good margin", hi, m_hi, "right", "top", -6, 4),
        ("Small sellers, thin margin", lo, m_lo, "left", "bottom", 6, -4),
        ("Big sellers, thin margin", hi, m_lo, "right", "bottom", -6, -4),
    ]:
        corners.append(
            alt.Chart(pd.DataFrame({"x": [at_x], "y": [at_y], "text": [text]}))
            .mark_text(align=align, baseline=baseline, dx=dx, dy=dy, fontSize=11, fontWeight=500, color=t["muted"])
            .encode(x=alt.X("x:Q", scale=x_scale), y=alt.Y("y:Q", scale=y_scale), text="text:N")
        )
    return style(alt.layer(v_rule, h_rule, *corners, points, name).properties(height=height))


def stacked_columns(long, wide, x, x_order, parts, colours, tooltip, label, height=250):
    """Columns split into parts (e.g. returning + new customers) with a label on top of each.

    long: one row per column per part (x, part, part_order, value)
    wide: one row per column (x, total, label)
    """
    t = tokens()
    hover = alt.selection_point(fields=[x], on="pointerover", clear="pointerout", empty=False)
    x_enc = alt.X(
        f"{x}:N",
        sort=x_order,
        title=None,
        axis=alt.Axis(labelAngle=0, labelPadding=8, domain=True, domainColor=t["line"]),
    )
    bars = (
        alt.Chart(long)
        .mark_bar(size=34, stroke=t["card"], strokeWidth=2)
        .encode(
            x=x_enc,
            y=alt.Y("value:Q", stack="zero", title=None, axis=alt.Axis(tickCount=4, grid=True, format="~s")),
            color=alt.Color("part:N", scale=alt.Scale(domain=parts, range=colours), legend=None),
            order=alt.Order("part_order:Q"),
            opacity=alt.condition(hover, alt.value(0.85), alt.value(1)),
            tooltip=tooltip,
        )
        .add_params(hover)
    )
    text = (
        alt.Chart(wide)
        .mark_text(dy=-9, fontSize=12, fontWeight=600, color=t["ink"])
        .encode(x=x_enc, y=alt.Y("total:Q"), text=f"{label}:N")
    )
    return style(alt.layer(bars, text).properties(height=height))


def bars_with_columns(df, category, value, first, second, tooltip, pick=None, step=44):
    """Horizontal bars, biggest at the top, with two text columns on the right.

    df needs a boolean 'focus' column. Pass pick='<field>' to let a click select a bar
    (selection name: 'pick').
    """
    t = tokens()
    # bars stop 140px short of the right edge, leaving room for the two text columns
    scale = alt.Scale(domain=[0, float(df[value].max())], range=[0, {"expr": "width - 140"}], nice=False)
    y = alt.Y(
        f"{category}:N",
        sort=alt.EncodingSortField(value, order="descending"),
        title=None,
        axis=alt.Axis(labelFontSize=13, labelColor=t["ink"], labelFontWeight=500, labelPadding=14),
    )
    bars = alt.Chart(df).mark_bar(size=18, cornerRadiusEnd=4, cursor="pointer" if pick else "default").encode(
        y=y,
        x=alt.X(f"{value}:Q", scale=scale, axis=None),
        color=alt.condition("datum.focus", alt.value(t["violet"]), alt.value(t["violet_soft"])),
        tooltip=tooltip,
    )
    if pick:
        bars = bars.add_params(alt.selection_point(name="pick", fields=[pick], on="click"))
    col1 = (
        alt.Chart(df)
        .mark_text(align="right", fontSize=12.5, fontWeight=600, color=t["ink"])
        .encode(y=y, x=alt.value({"expr": "width - 66"}), text=f"{first}:N")
    )
    col2 = (
        alt.Chart(df)
        .mark_text(align="right", fontSize=12, color=t["ink2"])
        .encode(y=y, x=alt.value({"expr": "width"}), text=f"{second}:N")
    )
    return style(alt.layer(bars, col1, col2).properties(height=alt.Step(step)))


def gain_loss_columns(df, x, x_order, tooltip, height=270):
    """For each stock count: stock found (violet, above the line) and stock lost (red, below it),
    with the net result as a tick and a label underneath.

    df columns: x, found, lost (positive numbers), net, net_text
    """
    t = tokens()
    df = df.assign(neg_lost=-df["lost"])
    x_enc = alt.X(f"{x}:N", sort=x_order, title=None, axis=alt.Axis(labelAngle=0, labelPadding=10, orient="bottom"))
    base = alt.Chart(df).encode(x=x_enc, tooltip=tooltip)
    found = base.mark_bar(size=26, cornerRadiusTopLeft=3, cornerRadiusTopRight=3, color=t["violet"]).encode(
        y=alt.Y("found:Q", title=None, axis=alt.Axis(format="~s", tickCount=5, grid=True))
    )
    lost = base.mark_bar(size=26, cornerRadiusBottomLeft=3, cornerRadiusBottomRight=3, color=t["down"]).encode(
        y="neg_lost:Q"
    )
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=t["muted"], strokeWidth=1).encode(y="y:Q")
    net = base.mark_tick(color=t["ink"], thickness=2.5, size=36).encode(y="net:Q")
    label = base.mark_text(dy=14, fontSize=11.5, fontWeight=600, color=t["ink2"]).encode(y="neg_lost:Q", text="net_text:N")
    return style(alt.layer(found, lost, zero, net, label).properties(height=height))


def route_grid(df, value, label, order, tooltip, height=230):
    """A from-branch x to-branch grid: darker means more. The value is written in each square.

    df columns: from_branch, to_branch, value, label (one row per route that has any value)
    order: the branches, in the order to show them
    """
    t = tokens()
    top = float(df[value].max()) if len(df) else 1.0
    labels = {"labelColor": t["ink2"], "labelFontSize": 11.5}
    x = alt.X("to_branch:O", sort=order, title="To", axis=alt.Axis(labelAngle=0, orient="top", labelPadding=6, titlePadding=8, **labels))
    y = alt.Y("from_branch:O", sort=order, title="From", axis=alt.Axis(labelPadding=8, titlePadding=10, **labels))
    # every square, so empty routes still show as faint cells
    frame = pd.DataFrame([(a, b) for a in order for b in order if a != b], columns=["from_branch", "to_branch"])
    empty = (
        alt.Chart(frame)
        .mark_rect(cornerRadius=5, color=t["grid"])
        .encode(x=alt.X("to_branch:O", sort=order), y=alt.Y("from_branch:O", sort=order))
    )
    cells = (
        alt.Chart(df)
        .mark_rect(cornerRadius=5)
        .encode(
            x=x,
            y=y,
            color=alt.Color(
                f"{value}:Q",
                scale=alt.Scale(range=[t["violet_soft"], t["violet"]], domainMin=0),
                legend=None,
            ),
            tooltip=tooltip,
        )
    )
    text = (
        alt.Chart(df)
        .mark_text(fontSize=11.5, fontWeight=600)
        .encode(
            x=x,
            y=y,
            text=f"{label}:N",
            color=alt.condition(f"datum.{value} > {top * 0.55}", alt.value("#FFFFFF"), alt.value(t["ink"])),
        )
    )
    chart = alt.layer(empty, cells, text).properties(height=height)
    return style(chart).configure_scale(bandPaddingInner=0.12)


def dot_strip(df, x, y, y_order, colour_field, colours, size_field, tooltip, x_title, height_step=34):
    """One row per item (e.g. supplier), one dot per event placed along x (e.g. days late).

    A vertical line marks zero. Dots of the same value are merged; bigger dot = more of them.
    """
    t = tokens()
    lo, hi = min(float(df[x].min()), -1), max(float(df[x].max()), 1)
    scale = alt.Scale(domain=[lo - 0.5, hi + 0.5], nice=False)
    zero = alt.Chart(pd.DataFrame({"z": [0]})).mark_rule(color=t["muted"], strokeWidth=1, opacity=0.6).encode(
        x=alt.X("z:Q", scale=scale)
    )
    dots = (
        alt.Chart(df)
        .mark_circle(opacity=0.9, stroke=t["card"], strokeWidth=1.5)
        .encode(
            x=alt.X(f"{x}:Q", scale=scale, title=x_title, axis=alt.Axis(tickMinStep=1, format="d", grid=False, domain=True, domainColor=t["line"])),
            y=alt.Y(
                f"{y}:N",
                sort=y_order,
                title=None,
                axis=alt.Axis(labelFontSize=12, labelColor=t["ink"], labelPadding=12, labelLimit=200, grid=True),
            ),
            color=alt.Color(f"{colour_field}:N", scale=alt.Scale(domain=list(colours), range=list(colours.values())), legend=None),
            size=alt.Size(f"{size_field}:Q", scale=alt.Scale(range=[70, 320]), legend=None),
            tooltip=tooltip,
        )
    )
    return style(alt.layer(zero, dots).properties(height=alt.Step(height_step)))
