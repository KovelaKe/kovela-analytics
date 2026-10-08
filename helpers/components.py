"""Building blocks written in HTML (header, summary, KPI strip, payment strip).

Streamlit shows them with st.html. Any text that comes from the database is
passed through esc() first so it can't break the page.
"""

import base64
import re
from html import escape as esc

from helpers.format import signed_pct, direction


def page_header(eyebrow, title):
    return f'<div class="k-eyebrow">{eyebrow}</div><h1 class="k-title">{esc(title)}</h1>'


def brief(headline, body):
    """The analyst's summary. Wrap key figures in hl() to give them the highlighter."""
    return f'<div class="k-brief"><p class="k-brief-head">{headline}</p><p class="k-brief-body">{body}</p></div>'


def hl(text):
    return f'<mark class="k-hl">{esc(text)}</mark>'


def card_head(title, sub="", legend=""):
    sub_html = f'<p class="k-card-sub">{sub}</p>' if sub else ""
    return f'<h3 class="k-card-title">{esc(title)}</h3>{sub_html}{legend}'


def legend(items):
    """items: list of (label, colour, style) where style is 'line', 'thin', 'tick' or 'bar'."""
    spans = []
    for label, colour, style in items:
        if style in ("bar", "dot"):
            mark = f'<i class="{style}" style="background:{colour}"></i>'
        else:
            mark = f'<i class="{style}" style="border-color:{colour}"></i>'
        spans.append(f"<span>{mark}{esc(label)}</span>")
    return f'<div class="k-legend">{"".join(spans)}</div>'


def sparkline(values, colour):
    """A tiny trend line (no axes) with a dot on the latest value."""
    if len(values) < 3:
        return ""
    w, h, pad = 88, 30, 3
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    xs = [pad + i * (w - 2 * pad) / (len(values) - 1) for i in range(len(values))]
    ys = [h - pad - (v - lo) / span * (h - 2 * pad) for v in values]
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
        f'<polyline points="{points}" fill="none" stroke="{colour}" stroke-width="1.75" '
        f'stroke-linecap="round" stroke-linejoin="round" opacity=".9"/>'
        f'<circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="3" fill="{colour}"/></svg>'
    )
    # shown as an image: st.html removes inline <svg> drawings
    data = base64.b64encode(svg.encode()).decode()
    return f'<img class="k-spark" src="data:image/svg+xml;base64,{data}" alt="">'


def kpi_strip(items, compare_label, spark_colour):
    """items: list of dicts with label, value, sub, change (fraction or None), spark (list).

    Instead of change, an item can give its own 'delta' text and 'way' ('up'/'down'/'flat'),
    e.g. a margin change written in percentage points.
    """
    tiles = []
    for item in items:
        change = item.get("change")
        if item.get("delta"):
            way = item.get("way", "flat")
            arrow = item.get("arrow") or {"up": "↑", "down": "↓", "flat": "→"}[way]
            delta = f'<span class="k-delta {way}" title="Change vs {esc(compare_label)}">{arrow} {esc(item["delta"])}</span>'
        elif change is None:
            delta = "<span></span>"  # nothing to compare with; the summary above says so
        else:
            way = direction(change)
            arrow = {"up": "↑", "down": "↓", "flat": "→"}[way]
            delta = (
                f'<span class="k-delta {way}" title="Change vs {esc(compare_label)}">'
                f"{arrow} {signed_pct(change)}</span>"
            )
        spark = sparkline(item.get("spark", []), spark_colour)
        # leave the footer out when there's no change and no trend line to show
        foot = f'<div class="k-kpi-foot">{delta}{spark}</div>' if spark or delta != "<span></span>" else ""
        tiles.append(
            '<div class="k-kpi">'
            f'<div class="k-kpi-label">{esc(item["label"])}</div>'
            f'<div class="k-kpi-value">{esc(item["value"])}</div>'
            f'<div class="k-kpi-sub">{esc(item["sub"])}</div>'
            f"{foot}</div>"
        )
    return f'<div class="k-kpis">{"".join(tiles)}</div>'


def payment_strip(rows, now_share, later_share):
    """rows: list of dicts with name, group ('now'/'later'), share (fraction), amount (text).

    Hovering a row in the list fades every other segment in the strip.
    """
    segments, lines, rules = [], [], []
    for i, row in enumerate(rows):
        css = f"m{i}"
        tip = f'{row["name"]} · {row["share"]:.1%} · {row["amount"]}'
        segments.append(
            f'<span class="k-seg {row["group"]} {css}" style="flex:{row["share"]:.4f}" title="{esc(tip)}"></span>'
        )
        lines.append(
            f'<div class="k-pay-row {css}"><i class="{row["group"]}"></i>'
            f'<span>{esc(row["name"])}</span>'
            f'<span class="val"><b>{row["share"]:.1%}</b><small>{esc(row["amount"])}</small></span></div>'
        )
        rules.append(f".k-pay:has(.k-pay-row.{css}:hover) .k-seg.{css}{{opacity:1}}")
    return (
        f"<style>{''.join(rules)}</style>"
        '<div class="k-pay">'
        f'<div class="k-pay-groups"><span>Paid at the till<b>{now_share:.0%}</b></span>'
        f"<span>Paid later<b>{later_share:.0%}</b></span></div>"
        f'<div class="k-pay-strip">{"".join(segments)}</div>'
        f'{"".join(lines)}</div>'
    )


def list_rows(rows):
    """A tidy list. rows: dicts with name, meta (small text under the name), tag (optional),
    value (right, bold) and note (right, small)."""
    html = []
    for row in rows:
        tag = f'<span class="k-tag">{esc(row["tag"])}</span>' if row.get("tag") else ""
        html.append(
            '<div class="k-list-row">'
            f'<div><div class="k-list-name">{esc(row["name"])}{tag}</div>'
            f'<div class="k-list-meta">{esc(row["meta"])}</div></div>'
            f'<div class="k-list-right"><div class="k-list-value">{esc(row["value"])}</div>'
            f'<div class="k-list-meta">{esc(row["note"])}</div></div></div>'
        )
    return f'<div class="k-list">{"".join(html)}</div>'


def compare_rows(rows):
    """Side-by-side groups. rows: dicts with name, share (fraction of the whole), detail text."""
    html = []
    for row in rows:
        html.append(
            '<div class="k-compare-row">'
            f'<div class="k-compare-top"><span class="k-compare-name">{esc(row["name"])}</span>'
            f'<span class="k-compare-share">{row["share"]:.0%}</span></div>'
            f'<div class="k-track"><span style="width:{row["share"] * 100:.1f}%"></span></div>'
            f'<div class="k-list-meta">{esc(row["detail"])}</div></div>'
        )
    return f'<div class="k-compare">{"".join(html)}</div>'


def status_strip(rows):
    """Stock split into states. rows: dicts with name, help (small text), colour, share (fraction),
    value and count (text).

    Hovering a row fades every other segment of the strip.
    """
    segments, lines, rules = [], [], []
    for i, row in enumerate(rows):
        css = f"s{i}"
        if row["share"] > 0:
            segments.append(
                f'<span class="k-seg {css}" style="flex:{row["share"]:.4f};background:{row["colour"]}" '
                f'title="{esc(row["name"])} · {row["share"]:.0%} · {esc(row["value"])}"></span>'
            )
        lines.append(
            f'<div class="k-band-row {css}"><i style="background:{row["colour"]}"></i>'
            f'<span class="nm">{esc(row["name"])}<small>{esc(row.get("help", ""))}</small></span>'
            f'<span class="cnt">{esc(row["count"])}</span>'
            f'<span class="val"><b>{esc(row["value"])}</b><small>{row["share"]:.0%}</small></span></div>'
        )
        rules.append(f".k-pay:has(.k-band-row.{css}:hover) .k-seg.{css}{{opacity:1}}")
    return (
        f"<style>{''.join(rules)}.k-pay:has(.k-band-row:hover) .k-seg{{opacity:.22}}</style>"
        f'<div class="k-pay"><div class="k-pay-strip" style="margin-top:1.1rem">{"".join(segments)}</div>'
        f'{"".join(lines)}</div>'
    )


def steps(stages, gaps):
    """A simple timeline: stages (names, with a small line under each) joined by labelled gaps.

    stages: list of (name, small text); gaps: one label per gap between stages, e.g. "12 hours".
    """
    parts = []
    for i, (name, small) in enumerate(stages):
        parts.append(f'<div class="k-step"><i></i><b>{esc(name)}</b><small>{esc(small)}</small></div>')
        if i < len(gaps):
            parts.append(f'<div class="k-step-gap"><span>{esc(gaps[i])}</span></div>')
    return f'<div class="k-steps">{"".join(parts)}</div>'


def scorecard(headers, rows):
    """A compact rating table. headers: column titles (first is the name column).

    rows: lists of cells. A cell is plain text, or a dict with:
      text, sub (small line under it), status ('good' / 'watch' / 'poor' - a coloured dot),
      bar (a fraction 0-1 drawn as a small bar under the text).
    """
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = []
    for row in rows:
        cells = []
        for i, cell in enumerate(row):
            cell = cell if isinstance(cell, dict) else {"text": cell}
            dot = f'<i class="k-dot {cell["status"]}"></i>' if cell.get("status") else ""
            sub = f'<small>{esc(cell["sub"])}</small>' if cell.get("sub") else ""
            bar = f'<span class="k-cell-bar"><span style="width:{cell["bar"] * 100:.1f}%"></span></span>' if cell.get("bar") is not None else ""
            cells.append(f'<td class="{"name" if i == 0 else "num"}">{dot}{esc(cell["text"])}{sub}{bar}</td>')
        body.append(f"<tr>{''.join(cells)}</tr>")
    return f'<div class="k-score-wrap"><table class="k-score"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def footnote(text):
    return f'<div class="k-foot">{text}</div>'


# ---------------------------------------------------------------------------------------
# Ask Kovela (page 9)
# ---------------------------------------------------------------------------------------

# Money and percentages in an AI answer: "KES 3,109,022", "KES 3.1M", "45.6%", "−2.4 %"
FIGURE = re.compile(r"KES\s?[\d,]+(?:\.\d+)?\s?[kKmM]?\b|[−-]?\d[\d,]*(?:\.\d+)?\s?%")


def asked(question, meta):
    """The question as it was asked, under a small line saying when and for which branches."""
    return f'<div class="k-eyebrow">{meta}</div><p class="k-asked-q">{esc(question)}</p>'


def answer_text(text, quiet=False, marks=2):
    """The AI's explanation, escaped, with its first money or percentage figures highlighted
    (the same yellow highlighter as the page summaries). quiet: a plainer style for 'can't answer'."""
    html, last = [], 0
    for count, match in enumerate(FIGURE.finditer(text)):
        if quiet or count >= marks:
            break
        html += [esc(text[last:match.start()]), hl(match.group())]
        last = match.end()
    html.append(esc(text[last:]))
    return f'<p class="k-answer-text{" quiet" if quiet else ""}">{"".join(html)}</p>'


def answer_tags(tags):
    """Small labels under an answer. tags: (text, kind) where kind is '' (violet), 'quiet' or 'bad'."""
    return '<div class="k-answer-tags">' + "".join(f'<span class="k-tag {kind}">{esc(text)}</span>' for text, kind in tags) + "</div>"


def answer_values(items):
    """A one-row answer shown as a few big figures. items: (label, value text)."""
    cells = "".join(f'<div class="k-value"><div class="k-kpi-label">{esc(label)}</div>'
                    f'<div class="k-value-big">{esc(value)}</div></div>' for label, value in items)
    return f'<div class="k-values">{cells}</div>'
