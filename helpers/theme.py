"""Kovela design tokens (colours, fonts) and the page-wide styles built from them.

Every colour used anywhere in the app comes from LIGHT or DARK below, so a brand
change is made here once.
"""

import streamlit as st

LIGHT = {
    "paper": "#F6F5F9",       # page background
    "card": "#FFFFFF",        # card background
    "ink": "#1D1429",         # main text
    "ink2": "#5B5368",        # secondary text
    "muted": "#8A8396",       # labels, axes
    "line": "#E5E1EC",        # hairlines and card borders
    "grid": "#EFECF4",        # chart gridlines
    "violet": "#5B2DBE",      # Kovela violet: the main data colour
    "violet_soft": "#DCD3F3", # the same bars when they are not in focus
    "ghost": "#B3ABC2",       # the comparison (previous period) line
    "later": "#D39200",       # money paid later (insurance, credit)
    "highlight": "#FFD60A",   # Kovela yellow: the highlighter
    "up": "#0F7B3F",
    "down": "#B42318",
    "up_bg": "#E6F4EC",
    "down_bg": "#FBEAE8",
    "flat_bg": "#EFEDF3",
    "hover_bg": "#F6F3FC",
    "shadow": "rgba(29, 20, 41, 0.14)",
    "hl_size": "58%",         # highlighter covers the lower part of the text...
    "hl_pos": "88%",
    "hl_text": "inherit",
}
DARK = {
    "paper": "#0F0B17",
    "card": "#18121F",
    "ink": "#F3EFF8",
    "ink2": "#BCB4C9",
    "muted": "#857D92",
    "line": "#2A2234",
    "grid": "#241D2E",
    "violet": "#9270EA",
    "violet_soft": "#3A2F55",
    "ghost": "#6F6682",
    "later": "#B88600",
    "highlight": "#FFD60A",
    "up": "#4ACB82",
    "down": "#FF8A7A",
    "up_bg": "rgba(74, 203, 130, 0.13)",
    "down_bg": "rgba(255, 138, 122, 0.13)",
    "flat_bg": "rgba(255, 255, 255, 0.07)",
    "hover_bg": "rgba(146, 112, 234, 0.09)",
    "shadow": "rgba(0, 0, 0, 0.5)",
    "hl_size": "100%",        # ...but fully in dark mode, with dark text on top
    "hl_pos": "50%",
    "hl_text": "#1D1429",
}

DISPLAY_FONT = "Red Hat Display"
TEXT_FONT = "Red Hat Text"
MONO_FONT = "Red Hat Mono"


def tokens():
    """The colours for the mode (light/dark) this viewer is using."""
    return DARK if st.context.theme.type == "dark" else LIGHT


def apply():
    """Add Kovela's page-wide styles. Called once per run, from app.py."""
    variables = "".join(f"--k-{name.replace('_', '-')}:{value};" for name, value in tokens().items())
    fonts = (
        f"--k-display:'{DISPLAY_FONT}',sans-serif;"
        f"--k-text:'{TEXT_FONT}',sans-serif;"
        f"--k-mono:'{MONO_FONT}',monospace;"
    )
    st.html(f"<style>:root{{{variables}{fonts}}}{CSS}</style>")


CSS = """
/* ---------- page frame ---------- */
[data-testid="stMainBlockContainer"] { max-width: 1240px; padding-top: 3.75rem; padding-bottom: 4rem; }
[data-testid="stMainBlockContainer"] > div { gap: 1.25rem; }

/* ---------- cards: any container whose key starts with k_card ---------- */
div[class*="st-key-k_card"] {
  background: var(--k-card);
  border: 1px solid var(--k-line);
  border-radius: 18px;
  padding: 22px 24px 16px;
  box-shadow: 0 1px 2px var(--k-shadow), 0 18px 40px -32px var(--k-shadow);
}

/* cards placed side by side stretch to the same height */
[data-testid="stHorizontalBlock"]:has(div[class*="st-key-k_card"]) { align-items: stretch !important; }
[data-testid="stHorizontalBlock"]:has(div[class*="st-key-k_card"]) > [data-testid="stColumn"] { align-self: stretch !important; }
[data-testid="stHorizontalBlock"]:has(div[class*="st-key-k_card"]) > [data-testid="stColumn"] > [data-testid="stVerticalBlock"] { height: 100% !important; }
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(> div[class*="st-key-k_card"]) { flex: 1 1 auto !important; display: flex !important; flex-direction: column; }
[data-testid="stLayoutWrapper"] > div[class*="st-key-k_card"] { flex: 1 1 auto !important; }

/* the hover toolbar would cover chart labels; tables keep theirs (search, download) */
[data-testid="stElementContainer"]:has([data-testid="stVegaLiteChart"]) [data-testid="stElementToolbar"] { display: none; }

/* ---------- sidebar menu (same aubergine in light and dark mode) ---------- */
section[data-testid="stSidebar"] { border-right: 1px solid #2C2340; }
[data-testid="stSidebarHeader"] { padding: 1.5rem 1.25rem .25rem 1.4rem; }
[data-testid="stSidebarHeader"] img { height: 2.15rem; }
[data-testid="stSidebarUserContent"] { padding: .25rem 1rem 1.5rem; }
[data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] { gap: 2px; }
.k-client {
  margin: .9rem 0 .6rem; padding: .85rem .95rem .8rem; border-radius: 12px;
  background: rgba(255, 255, 255, .045); border: 1px solid rgba(255, 255, 255, .07);
}
.k-client-label { display: flex; align-items: center; justify-content: space-between;
  font: 500 10px/1 var(--k-mono); letter-spacing: .14em; text-transform: uppercase; color: #8F84A8; }
.k-client-name { font: 650 1rem/1.25 var(--k-display); letter-spacing: -.01em; color: #FFFFFF; margin-top: .5rem; }
.k-client-meta { font: 400 .78rem/1.35 var(--k-text); color: #A99FBE; margin-top: .2rem; }
.k-demo {
  font: 600 9.5px/1 var(--k-mono); letter-spacing: .1em; color: #1D1429;
  background: #FFD60A; padding: .22rem .38rem; border-radius: 5px;
}
.k-nav-section {
  font: 500 10px/1 var(--k-mono); letter-spacing: .14em; text-transform: uppercase;
  color: #8F84A8; margin: 1.15rem .7rem .4rem;
}
[data-testid="stSidebar"] [data-testid="stPageLink"] a {
  position: relative; border-radius: 10px; padding: .42rem .7rem; margin: 0;
  transition: background .15s ease;
}
[data-testid="stSidebar"] [data-testid="stPageLink"] a { color: #D9D1E8; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a p { font-size: .9rem; font-weight: 500; color: #D9D1E8; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a [data-testid="stIconMaterial"] { color: #A99FBE; font-size: 1.15rem; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover { background: rgba(255, 255, 255, .06); }
/* the current page: nav.py adds the "k-here" rule for its link */
[data-testid="stSidebar"] [data-testid="stPageLink"] a[disabled] { opacity: .5; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a[disabled]::after {
  content: "Soon"; margin-left: auto; font: 500 9.5px/1 var(--k-mono); letter-spacing: .08em;
  text-transform: uppercase; color: #A99FBE; border: 1px solid rgba(255, 255, 255, .14);
  padding: .2rem .35rem; border-radius: 5px;
}
.k-nav-foot { margin: 1.6rem .7rem .3rem; padding-top: 1rem; border-top: 1px solid rgba(255, 255, 255, .08); }
.k-nav-foot .k-client-meta { margin-top: .45rem; }
[data-testid="stSidebar"] .st-key-refresh_data button { padding-left: .7rem; color: #B9A6EC; }

/* ---------- page header ---------- */
.k-eyebrow {
  font: 500 11px/1.3 var(--k-mono);
  letter-spacing: .14em;
  text-transform: uppercase;
  color: var(--k-muted);
}
.k-eyebrow b { color: var(--k-violet); font-weight: 600; }
.k-title {
  font: 700 2.75rem/1 var(--k-display);
  letter-spacing: -.03em;
  color: var(--k-ink);
  margin: .45rem 0 0;
  padding: 0;
}

/* ---------- the brief: the analyst's summary, with highlighter ---------- */
.k-brief { margin: .2rem 0 .3rem; }
.k-brief-head {
  font: 600 1.7rem/1.32 var(--k-display);
  letter-spacing: -.018em;
  color: var(--k-ink);
  margin: 0 0 .55rem;
  max-width: 54rem;
  text-wrap: balance;
}
.k-brief-body {
  font: 400 1.04rem/1.62 var(--k-text);
  color: var(--k-ink2);
  margin: 0;
  max-width: 50rem;
}
.k-brief-body strong { color: var(--k-ink); font-weight: 600; }
mark.k-hl {
  color: var(--k-hl-text);
  background-color: transparent;
  background-image: linear-gradient(var(--k-highlight), var(--k-highlight));
  background-repeat: no-repeat;
  background-position: 0 var(--k-hl-pos);
  background-size: 100% var(--k-hl-size);
  border-radius: .18em .3em .22em .34em;
  padding: 0 .14em;
  margin: 0 -.02em;
  -webkit-box-decoration-break: clone;
  box-decoration-break: clone;
  animation: k-sweep .75s cubic-bezier(.3, .7, .2, 1) both;
}
mark.k-hl:nth-of-type(2) { animation-delay: .28s; }
mark.k-hl:nth-of-type(3) { animation-delay: .56s; }
@keyframes k-sweep { from { background-size: 0% var(--k-hl-size); } }

/* ---------- KPI strip ---------- */
.k-kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  background: var(--k-card);
  border: 1px solid var(--k-line);
  border-radius: 18px;
  box-shadow: 0 1px 2px var(--k-shadow), 0 18px 40px -32px var(--k-shadow);
}
.k-kpi { padding: 20px 22px 18px; min-width: 0; }
.k-kpi + .k-kpi { border-left: 1px solid var(--k-line); }
.k-kpi-label { font: 500 .82rem/1.2 var(--k-text); color: var(--k-ink2); }
.k-kpi-value {
  font: 700 2.05rem/1.05 var(--k-display);
  letter-spacing: -.025em;
  color: var(--k-ink);
  margin: .5rem 0 .2rem;
  white-space: nowrap;
}
.k-kpi-sub { font: 400 .8rem/1.3 var(--k-text); color: var(--k-muted); }
.k-kpi-foot { display: flex; align-items: flex-end; justify-content: space-between; gap: .5rem; margin-top: .9rem; min-height: 30px; }
.k-delta {
  display: inline-flex; align-items: center; gap: .3rem;
  font: 600 .78rem/1 var(--k-text);
  font-variant-numeric: tabular-nums;
  padding: .32rem .55rem;
  border-radius: 999px;
  white-space: nowrap;
}
.k-delta.up { color: var(--k-up); background: var(--k-up-bg); }
.k-delta.down { color: var(--k-down); background: var(--k-down-bg); }
.k-delta.flat { color: var(--k-ink2); background: var(--k-flat-bg); }
.k-delta.none { color: var(--k-muted); background: transparent; padding-left: 0; font-weight: 400; }
.k-spark { width: 88px; height: 30px; flex: none; display: block; }
@media (max-width: 960px) {
  .k-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .k-kpi:nth-child(3) { border-left: none; }
  .k-kpi:nth-child(n+3) { border-top: 1px solid var(--k-line); }
  .k-title { font-size: 2.2rem; }
  .k-brief-head { font-size: 1.4rem; }
}

/* ---------- card headers ---------- */
.k-card-title { font: 650 1.1rem/1.25 var(--k-display); letter-spacing: -.01em; color: var(--k-ink); margin: 0; }
.k-card-sub { font: 400 .86rem/1.5 var(--k-text); color: var(--k-ink2); margin: .3rem 0 0; max-width: 46rem; }
.k-card-sub strong { color: var(--k-ink); font-weight: 600; }
.k-legend { display: flex; flex-wrap: wrap; gap: 1.1rem; margin-top: .7rem; font: 500 .76rem/1 var(--k-text); color: var(--k-ink2); }
.k-legend span { display: inline-flex; align-items: center; gap: .45rem; }
.k-legend i { display: inline-block; width: 18px; border-top: 2.5px solid; border-radius: 2px; }
.k-legend i.thin { border-top-width: 1.5px; }
.k-legend i.tick { width: 2px; height: 14px; border-top: 0; border-left: 2px solid; border-radius: 0; }
.k-legend i.bar { width: 14px; height: 9px; border: 0; border-radius: 2px; }
.k-legend i.dot { width: 9px; height: 9px; border: 0; border-radius: 50%; }
.k-mini-title { font: 500 .8rem/1.2 var(--k-text); color: var(--k-ink2); margin: .9rem 0 .1rem; }

/* ---------- payments ---------- */
.k-pay-groups { display: flex; justify-content: space-between; margin-top: 1.1rem; font: 500 .76rem/1 var(--k-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--k-muted); }
.k-pay-groups b { font-weight: 600; color: var(--k-ink); margin-left: .35rem; letter-spacing: 0; }
.k-pay-strip { display: flex; gap: 3px; height: 16px; margin: .55rem 0 1.1rem; }
.k-seg { border-radius: 3px; transition: opacity .18s ease; min-width: 4px; }
.k-seg:first-child { border-radius: 8px 3px 3px 8px; }
.k-seg:last-child { border-radius: 3px 8px 8px 3px; }
.k-seg.now { background: var(--k-violet); }
.k-seg.later { background: var(--k-later); }
.k-pay-row {
  display: grid; grid-template-columns: 12px minmax(4rem, 1fr) auto; align-items: center; gap: .75rem;
  padding: .55rem .6rem; margin: 0 -.6rem; border-radius: 10px;
  font: 400 .9rem/1.2 var(--k-text); color: var(--k-ink);
  transition: background .15s ease;
}
.k-pay-row + .k-pay-row { border-top: 1px solid var(--k-line); }
.k-pay-row:hover { background: var(--k-hover-bg); border-top-color: transparent; }
.k-pay-row:hover + .k-pay-row { border-top-color: transparent; }
.k-pay-row i { width: 10px; height: 10px; border-radius: 3px; }
.k-pay-row i.now { background: var(--k-violet); }
.k-pay-row i.later { background: var(--k-later); }
/* a right-hand cell with a bold figure on top and a small one underneath */
.k-pay-row .val, .k-band-row .val { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.k-pay-row .val b, .k-band-row .val b { display: block; font-weight: 600; color: var(--k-ink); }
.k-pay-row .val small, .k-band-row .val small { display: block; font-size: .76rem; color: var(--k-muted); margin-top: .12rem; }
.k-pay:has(.k-pay-row:hover) .k-seg { opacity: .22; }

/* ---------- lists (e.g. products not selling) ---------- */
.k-list { margin-top: 1rem; }
.k-list-row {
  display: flex; justify-content: space-between; align-items: center; gap: 1rem;
  padding: .65rem .6rem; margin: 0 -.6rem; border-radius: 10px; transition: background .15s ease;
}
.k-list-row + .k-list-row { border-top: 1px solid var(--k-line); }
.k-list-row:hover { background: var(--k-hover-bg); }
.k-list-name { font: 500 .92rem/1.3 var(--k-text); color: var(--k-ink); }
.k-list-meta { font: 400 .78rem/1.35 var(--k-text); color: var(--k-muted); margin-top: .15rem; }
.k-list-right { text-align: right; flex: none; }
.k-list-value { font: 600 .92rem/1.3 var(--k-text); color: var(--k-ink); font-variant-numeric: tabular-nums; }
.k-tag {
  display: inline-block; margin-left: .5rem; padding: .12rem .4rem; border-radius: 6px; vertical-align: 1px;
  font: 500 .64rem/1.2 var(--k-mono); letter-spacing: .06em; text-transform: uppercase;
  color: var(--k-violet); background: var(--k-hover-bg); border: 1px solid var(--k-line);
}
.k-more { font: 400 .82rem/1.4 var(--k-text); color: var(--k-muted); margin-top: .6rem; }

/* ---------- comparison rows (e.g. prescription vs over the counter) ---------- */
.k-compare { margin-top: 1.2rem; display: grid; gap: 1.2rem; }
.k-compare-top { display: flex; justify-content: space-between; align-items: baseline; }
.k-compare-name { font: 500 .95rem/1.2 var(--k-text); color: var(--k-ink); }
.k-compare-share { font: 700 1.5rem/1 var(--k-display); letter-spacing: -.02em; color: var(--k-ink); }
.k-track { height: 8px; border-radius: 99px; background: var(--k-violet-soft); margin: .55rem 0 .45rem; overflow: hidden; }
.k-track span { display: block; height: 100%; border-radius: 99px; background: var(--k-violet); }

/* ---------- stock health rows ---------- */
.k-pay { container-type: inline-size; }  /* rows below adapt to the card's width */
.k-band-row {
  display: grid; grid-template-columns: 12px minmax(5.5rem, 1fr) auto auto; align-items: center; gap: .75rem;
  padding: .55rem .6rem; margin: 0 -.6rem; border-radius: 10px;
  font: 400 .9rem/1.2 var(--k-text); color: var(--k-ink); transition: background .15s ease;
}
.k-band-row + .k-band-row { border-top: 1px solid var(--k-line); }
.k-band-row:hover { background: var(--k-hover-bg); }
.k-band-row i { width: 10px; height: 10px; border-radius: 50%; align-self: start; margin-top: .3rem; }
.k-band-row .nm small { display: block; font-size: .76rem; color: var(--k-muted); margin-top: .12rem; }
.k-band-row .cnt { color: var(--k-muted); font-size: .8rem; white-space: nowrap; }
@container (max-width: 400px) {
  .k-band-row { grid-template-columns: 12px minmax(5.5rem, 1fr) auto; gap: .6rem; }
  .k-band-row .cnt { display: none; }
}

/* ---------- timeline (e.g. requested -> dispatched -> received) ---------- */
.k-steps { display: flex; align-items: flex-start; margin: 2.6rem 0 1rem; }
.k-step { flex: none; display: flex; flex-direction: column; align-items: center; text-align: center; width: 6.5rem; }
.k-step i { width: 14px; height: 14px; border-radius: 50%; background: var(--k-card); border: 3px solid var(--k-violet); }
.k-step:last-child i { background: var(--k-violet); }
.k-step b { font: 600 .9rem/1.2 var(--k-text); color: var(--k-ink); margin-top: .55rem; }
.k-step small { font: 400 .76rem/1.3 var(--k-text); color: var(--k-muted); margin-top: .15rem; }
.k-step-gap { flex: 1 1 auto; position: relative; height: 14px; margin: 0 -2.4rem; min-width: 3rem; }
.k-step-gap::before { content: ""; position: absolute; left: 0; right: 0; top: 6px; border-top: 2px dashed var(--k-violet-soft); }
.k-step-gap span {
  position: absolute; left: 50%; top: -1.55rem; transform: translateX(-50%); white-space: nowrap;
  font: 600 .8rem/1 var(--k-text); color: var(--k-violet); background: var(--k-card); padding: 0 .35rem;
}

/* ---------- scorecard (e.g. suppliers) ---------- */
.k-score-wrap { overflow-x: auto; margin: 1rem -.4rem 0; }
.k-score { width: 100%; border-collapse: collapse; font: 400 .88rem/1.3 var(--k-text); color: var(--k-ink); }
.k-score th {
  font: 500 10px/1.2 var(--k-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--k-muted);
  text-align: right; padding: .5rem .6rem .6rem; white-space: nowrap; border-bottom: 1px solid var(--k-line);
}
.k-score th:first-child { text-align: left; }
.k-score td { padding: .7rem .6rem; border-bottom: 1px solid var(--k-line); vertical-align: top; }
.k-score tbody tr:last-child td { border-bottom: 0; }
.k-score tbody tr:hover td { background: var(--k-hover-bg); }
.k-score td.name { font-weight: 600; min-width: 11rem; }
.k-score td.num { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.k-score td small { display: block; font-size: .74rem; font-weight: 400; color: var(--k-muted); margin-top: .15rem; }
.k-score td.name small { white-space: normal; }
.k-cell-bar { display: block; height: 4px; border-radius: 99px; background: var(--k-violet-soft); margin-top: .4rem; min-width: 4rem; }
.k-cell-bar span { display: block; height: 100%; border-radius: 99px; background: var(--k-violet); }
.k-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: .45rem; vertical-align: 1px; }
.k-dot.good { background: #0CA30C; }
.k-dot.watch { background: #FAB219; }
.k-dot.poor { background: #D03B3B; }

/* ---------- footer ---------- */
.k-foot { font: 400 .78rem/1.5 var(--k-text); color: var(--k-muted); margin-top: .5rem; }

/* ---------- chart tooltips ---------- */
#vg-tooltip-element {
  font-family: var(--k-text) !important;
  font-size: 12.5px !important;
  color: var(--k-ink) !important;
  background: var(--k-card) !important;
  border: 1px solid var(--k-line) !important;
  border-radius: 12px !important;
  box-shadow: 0 16px 36px -14px var(--k-shadow) !important;
  padding: 10px 12px !important;
}
#vg-tooltip-element table tr td.key { color: var(--k-muted) !important; font-weight: 400 !important; padding-right: 14px !important; }
#vg-tooltip-element table tr td.value { font-weight: 600 !important; font-variant-numeric: tabular-nums; }

/* ---------- Ask Kovela ---------- */
.k-asked-q { font: 500 1.02rem/1.45 var(--k-text); color: var(--k-ink2); margin: .4rem 0 0; }
.k-asked-q::before { content: "\\201C"; }
.k-asked-q::after { content: "\\201D"; }
.k-answer-text {
  font: 600 1.42rem/1.38 var(--k-display); letter-spacing: -.015em; color: var(--k-ink);
  margin: .85rem 0 .1rem; max-width: 54rem; text-wrap: pretty;
}
.k-answer-text.quiet { font: 500 1.06rem/1.5 var(--k-text); letter-spacing: 0; color: var(--k-ink2); }
.k-answer-tags { display: flex; flex-wrap: wrap; gap: .4rem; }
.k-answer-tags .k-tag { margin: 0; }
.k-tag.quiet { color: var(--k-ink2); background: var(--k-flat-bg); }
.k-tag.bad { color: var(--k-down); background: var(--k-down-bg); }
.k-values { display: flex; flex-wrap: wrap; gap: .6rem 2.6rem; margin: .2rem 0 .1rem; }
.k-value-big {
  font: 700 1.65rem/1.1 var(--k-display); letter-spacing: -.02em; color: var(--k-ink);
  margin-top: .35rem; font-variant-numeric: tabular-nums;
}
.k-ask-try {
  font: 500 10.5px/1 var(--k-mono); letter-spacing: .14em; text-transform: uppercase;
  color: var(--k-muted); margin: .4rem 0 .1rem;
}
/* the line under the examples saying which mode answers (Fast: cloud, demo data / Private: this computer) */
.k-mode-note {
  font: 400 .8rem/1.5 var(--k-text); color: var(--k-muted); margin: .55rem 0 .1rem;
  padding-top: .6rem; border-top: 1px solid var(--k-line);
}
.k-mode-note b { color: var(--k-ink2); font-weight: 600; }
.k-method { font: 400 .86rem/1.55 var(--k-text); color: var(--k-ink2); margin: 0 0 .5rem; }
.k-method b { color: var(--k-ink); font-weight: 600; }
.k-method ul { margin: .2rem 0 .4rem 1.1rem; padding: 0; }

/* ---------- laptops: smaller side margins, so cards side by side have room ---------- */
@media (max-width: 1280px) {
  [data-testid="stMainBlockContainer"] { padding-left: 2.25rem; padding-right: 2.25rem; }
}

/* ---------- phones ---------- */
@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"] { padding-top: 4.5rem; }
  div[class*="st-key-k_card"] { padding: 16px 16px 10px; border-radius: 14px; }
  .k-title { font-size: 2rem; }
  .k-brief-head { font-size: 1.25rem; }
  .k-brief-body { font-size: .95rem; }
  .k-kpi { padding: 14px 14px 12px; }
  .k-kpi-value { font-size: 1.5rem; }
  .k-spark { width: 60px; }
  .k-answer-text { font-size: 1.18rem; }
  .k-value-big { font-size: 1.3rem; }
}

@media (prefers-reduced-motion: reduce) {
  mark.k-hl { animation: none; }
  .k-seg, .k-pay-row { transition: none; }
}
"""
