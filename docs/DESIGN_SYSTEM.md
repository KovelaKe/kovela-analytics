# Design system

How Kovela Analytics looks, reads and behaves, and why. Everything here is implemented in
`helpers/theme.py` (colours and CSS), `helpers/components.py` (HTML blocks), `helpers/charts.py`
(charts) and `.streamlit/config.toml` (Streamlit's own widgets). To change the brand, change those
files. Pages never set colours or fonts themselves.

---

## 1. Principles

1. **The finding comes first.** Every page opens with two or three sentences an analyst would say
   to the owner ("Revenue is up 7.8%… the growth came from more sales…"), generated from the data.
   The charts are the evidence underneath.
2. **Charts are chosen by what the data shows.** Analyse first, then pick the form. A flat pattern
   gets a small chart and one sentence, not a big heatmap.
3. **Every card says what to do.** Lists are written as actions: "Act on these first",
   "Running low: reorder these", "Gone quiet: worth a call".
4. **One signature, everything else quiet.** The yellow highlighter on the key figures in the summary
   is the only loud element. Colour in charts means something; nothing is decorative.
5. **It works everywhere.** Light and dark mode, phone to desktop, colour-blind safe, with a table
   behind every chart.

## 2. Brand

Taken from Kovela's flyers: **violet** and **sunflower yellow**, with a geometric sans typeface.

### 2.1 Logo
- **Mark** (`assets/kovela-mark.svg`): a violet rounded square (`#5B2DBE`, 25% corner radius), a white
  "K" drawn in three rounded strokes, and a yellow dot (`#FFD60A`) at the top right like a spark.
- **Logo** (`assets/kovela-logo.svg`): the mark plus "**Kovela** Analytics". "Kovela" is in Red Hat
  Display 750, white; "Analytics" is in Red Hat Display 450, lavender `#B9A6EC`. The letters are
  drawn as outlines by `tools/make_logo.py`, so the logo never depends on an installed font.
- The full logo sits at the top of the sidebar; when the sidebar is closed, only the mark shows.

### 2.2 Colours

Every colour is a named token. Pages use the token, never a raw hex code.

| Token | Light | Dark | Used for |
|---|---|---|---|
| `paper` | `#F6F5F9` | `#0F0B17` | Page background |
| `card` | `#FFFFFF` | `#18121F` | Cards |
| `ink` | `#1D1429` | `#F3EFF8` | Main text |
| `ink2` | `#5B5368` | `#BCB4C9` | Secondary text |
| `muted` | `#8A8396` | `#857D92` | Labels, axes, small print |
| `line` | `#E5E1EC` | `#2A2234` | Card borders, dividers |
| `grid` | `#EFECF4` | `#241D2E` | Chart gridlines |
| `violet` | `#5B2DBE` | `#9270EA` | **The main data colour** |
| `violet_soft` | `#DCD3F3` | `#3A2F55` | The same data when not in focus; "returning", "will sell" |
| `ghost` | `#B3ABC2` | `#6F6682` | The comparison line (previous period) |
| `later` | `#D39200` | `#B88600` | Money paid later (insurance, credit) |
| `highlight` | `#FFD60A` | `#FFD60A` | The highlighter |
| `up` / `up_bg` | `#0F7B3F` / `#E6F4EC` | `#4ACB82` / 13% | Good change |
| `down` / `down_bg` | `#B42318` / `#FBEAE8` | `#FF8A7A` / 13% | Bad change; stock missing |
| `flat_bg` | `#EFEDF3` | 7% white | No real change |
| `hover_bg` | `#F6F3FC` | 9% violet | Row hover |

**Sidebar** (the same in both modes): background `#1D1429` (light mode) and `#150F1F` (dark mode);
text `#E9E3F4`; links `#D9D1E8`; section labels `#8F84A8`; current page `rgba(146,112,234,.22)`
with a yellow `#FFD60A` marker bar and icon.

**Status colours** (never used for anything but status, and always shown with a written label):

| State | Colour |
|---|---|
| Out of stock / expired | `#D03B3B` |
| Running low | `#FAB219` |
| Healthy | `#0CA30C` |
| Overstocked / likely to expire unsold | `#EC835A` |
| Heavily overstocked | `#B4532A` |
| Not selling | `#8A8396` |

**Checked for colour-blindness.** Chart colour pairs were run through a colour-blindness checker.
Violet vs grey (trend lines) and violet vs amber (payments) pass the colour-blind separation test
in both modes. The grey comparison line is grey on purpose, to push it into the background, and it
is always labelled.

### 2.3 Type

Three faces from one family (free, from Google Fonts):

| Role | Font | Where |
|---|---|---|
| Display | **Red Hat Display** | Titles, the summary headline, big numbers, card titles |
| Text | **Red Hat Text** | Everything you read: body text, labels, tables, chart text |
| Mono | **Red Hat Mono** | Small uppercase labels: eyebrows, sidebar sections, tags |

| Element | Size / weight | Details |
|---|---|---|
| Page title | 2.75rem / 700 | Letter spacing −0.03em; 2.2rem on laptops, 2rem on phones |
| Eyebrow | 11px / 500 mono | UPPERCASE, +0.14em spacing; the first part in violet |
| Summary headline | 1.7rem / 600 display | −0.018em; balanced line breaks |
| Summary body | 1.04rem / 400 | Line height 1.62; bold figures in `ink` |
| Number tile value | 2.05rem / 700 display | −0.025em |
| Number tile label | 0.82rem / 500 | `ink2` |
| Card title | 1.1rem / 650 display | |
| Card explanation | 0.86rem / 400 | Line height 1.5, `ink2` |
| Small print | 0.78rem | `muted` |

Numbers in tables and lists use tabular figures (`font-variant-numeric: tabular-nums`) so they line
up; big standalone numbers don't.

## 3. Layout

- **Page:** content up to 1240px wide; side margins 2.25rem on screens up to 1280px wide;
  3.75rem space at the top.
- **Card:** white (`card`), 1px `line` border, **18px** corner radius, padding 22px 24px 16px, a
  very soft shadow. 14px radius and 16px padding on phones.
- **Rows of cards:** two cards side by side (common splits 1.3 : 1 and 1 : 1.25), stretched to the
  same height. They stack on phones.
- **Page order, always the same:**
  1. eyebrow + title, with the pickers on the right
  2. the summary
  3. four number tiles
  4. the main chart (full width) or two cards
  5. action list + branch chart
  6. the full table
  7. a "Numbers behind these charts" expander where needed
  8. a footnote
- **Number tiles:** one card with four tiles split by hairlines (not four separate boxes); two per
  row on screens under 960px.

## 4. Components

| Component | Looks like | Rules |
|---|---|---|
| **Eyebrow + title** | `ALL BRANCHES · 4 MAY – 1 AUG 2026` above a big title | The eyebrow says exactly what's being shown |
| **Summary with highlighter** | A large headline sentence with 1–2 figures marked in yellow, then 1–3 plain sentences | The marker covers the lower 58% of the text in light mode and the full height (with dark text) in dark mode. It sweeps in from left to right over 0.75s, the second mark 0.28s later; no animation for people who turn motion off. |
| **Number tile** | Label · big value · small context line · change pill · small trend line | The pill is green, red or grey with an arrow (↑ ↓ →), and has a hover title saying what it's compared with. Losses use reversed colours (up = red). Stock value change, number of transfers and supplier spend are grey: more isn't automatically good or bad. The footer is left out when there's nothing to show. |
| **Card head** | Title, one or two explanatory sentences, optional key | The explanation says what to look for, and often the finding ("Worth a look: …") |
| **Key** | Small marks + labels | Lines for lines, bars for bars, a tick for ticks, dots for dots: the key matches the chart |
| **Action list** | Name + tag (branch or type) + small line; bold value + note on the right | Rows separated by hairlines; hover tints the row |
| **Split strip** | A thin bar split into segments with 3px gaps, rows underneath | Hovering a row fades the other segments |
| **Compare rows** | Name, big share %, a share bar, small details | For two or three groups |
| **Tags** | `NAKURU`, `RX` | Mono 0.64rem uppercase, violet on a pale tint |
| **"Soon" tag** | In the sidebar for pages not built | Greyed link + outlined "SOON" |
| **Timeline** | Circles joined by a dashed line, time between steps written above it | For processes (Requested → Dispatched → Received) |
| **Scorecard** | A table with mono uppercase column titles; cells with a status dot, value and small line; a spend bar | The targets behind the dots are written in the card's explanation |
| **Footnote** | Small grey text | How the numbers were worked out, plus "Demo data" when `demo = true` |
| **Tooltips** | White card, 12px corners, soft shadow | Labels in grey, values bold |
| **Question box** (Ask Kovela) | A card with a wide text box, a violet "Ask" button, and example questions as chips underneath | Enter asks; a chip asks straight away. While it works, one status line says what it's doing ("Writing the query…") |
| **Answer card** (Ask Kovela) | Eyebrow (`YOU ASKED · 17:42 · ALL BRANCHES`), the question in quotes, then the answer in Red Hat Display 1.42rem with its first one or two KES or % figures in the **highlighter**; status tags; 👍/👎 on the right; the numbers; a "How this was worked out" fold-out | The highlighter is the same signature as the page summaries. A one-row answer is shown as big figures; anything longer as a sortable table with KES and % formats. "Can't answer" uses a plainer grey style, never red; red is only for blocked or failed. The SQL, the timings and what the lookup found are always one click away. |

## 5. Charts

**Library:** Altair (Vega-Lite), always through `helpers/charts.py` and shown with `theme=None`.

**The shared style (`style()`):**
- Transparent background (the card shows through); no frame around the chart.
- Axes: labels 11px `muted`, no tick marks, no axis lines; hairline gridlines in `grid` along the
  value axis only.
- Font: Red Hat Text.

**Marks**

| Mark | Spec |
|---|---|
| Lines | 2.5px for "this period", 1.5px for the comparison; round ends |
| Bars | 16–18px thick (horizontal), 26–34px (columns); 4px rounded end, square at the baseline |
| Stacked parts | 2px gap between segments (a stroke in the card colour) |
| Dots | 64–90 size with a 2px ring in the card colour |
| Comparison tick | 2px, `ink`, slightly longer than the bar is thick |

**Colour by job**

| Job | Colour |
|---|---|
| The thing being measured | `violet` |
| Things not in focus | `violet_soft` (or 30% opacity) |
| Previous period | `ghost` |
| A second meaningful group | `later` (amber) |
| States | The status colours, always labelled |
| Gains vs losses | `violet` up, `down` (red) down |

**Choosing the form**

| The data's job | Form used here |
|---|---|
| Change over time, compared | Line against a ghost line of the previous period (aligned by shifting dates) |
| Rank things by size | Horizontal bars, biggest first, values in fixed columns on the right |
| Size now vs before | Bars with a tick for "before" |
| Part of a whole | A thin split strip with rows underneath, or a stacked bar |
| Two measures per item | A scatter (product map) with median lines and named corners |
| A flat pattern | Small columns with the biggest picked out, plus a sentence |
| Gains vs losses over time | Columns above and below a zero line, with a net tick |
| Flows between places | A from × to grid of squares, darker = more, value written inside; two grids side by side to compare "what happened" with "what should happen" |
| A process with steps | A small timeline with the average time between steps |
| Rate several things on several measures | A scorecard table: value + coloured dot per cell, against targets shown in the card |
| Early or late, per item | A dot strip: one row per item, dots along a line with zero marked |

**Rules**
- **Never two value axes on one chart.** Use two charts.
- **Label selectively:** the latest point, the biggest bar, the months that matter. Never every point.
- **Values beside bars go in fixed columns,** in space kept free inside the chart, so they never
  collide.
- **Starting the value axis at zero:** required for bars and areas; lines may start higher to show
  movement.
- **Hover:** a guide line and dots on line charts; a tooltip on every bar, dot and cell.
- **Every chart has a table version** on the page (a table card or a "Numbers behind these charts"
  expander).

## 6. Interaction

| Pattern | Where |
|---|---|
| Click a bar to focus the whole page on a branch; "Show all" to undo | Sales overview, Stock levels, Expiry risk, Stock loss |
| Branch picker filters to transfers sent *or* received by that branch | Branch transfers |
| Click a category to pick out its products | Products & profit |
| Period chips + branch dropdown at the top, remembered across pages | Every page |
| Measure chips + Day/Week/Month buttons on the trend | Sales overview |
| Dropdown filter (with counts) above a table | Stock levels, Expiry risk, Stock loss, Branch transfers, Suppliers |
| Type buttons above a table | Customers |
| Sortable, searchable tables with small trend lines | Products, Customers, every inventory page |
| Hover a list row to highlight its segment | Payments, Stock health |
| Collapsible sidebar; closed on phones by default | Everywhere |
| Refresh data | Sidebar |
| Type a question, or click an example chip | Ask Kovela |
| 👍 / 👎 on each answer; the owner turns 👍 answers into worked examples | Ask Kovela |

## 7. Writing

- **Plain words, the owner's side of the screen.** "Money that arrives after the sale, not at the
  till", not "deferred receivables".
- **Sentence case** everywhere ("Stock value over time", not "Stock Value Over Time").
- **The summary is computed, never typed:** it picks "is up / is down / held steady",
  "grew slowest / shrank", "every count / 3 of 4 counts", and adds "your largest branch" only when
  true.
- **Say what to do:** "Reorder these", "Hold off reordering these, or move them to a branch that
  sells more", "Worth a call or a message, starting with the biggest spenders".
- **Be honest about the data:** "February is left out because it's the first month of data",
  "Trade is steady through the week".
- **Numbers:**
  - Money is `KES 33.4M`, `KES 371k` or `KES 2,951`.
  - Changes are `+7.8%` or `−0.6%`, with a true minus sign (−, not -).
  - Margin changes are in points (`+0.1 pts`).
  - Dates are `4 May` or `1 Aug 2026`.
- **Empty states give directions:** "No sales in this period for this branch. Pick a longer period
  or another branch."

## 8. Responsiveness and access

- **Cards adapt to their own width, not just the screen** (CSS container queries). For example, the
  stock health rows drop the item count and stack each figure over its percentage when the card is
  narrow.
- **Phones:**
  - smaller title and summary
  - number tiles two per row
  - chips wrap
  - the sidebar closed by default
  - tables scroll sideways inside their card
- **Checked automatically** at 390, 1024 and 1440px in light and dark mode: nothing may stick out of
  the screen or a card (`tests/browser_check.mjs`).
- **Status is never colour alone:** every state has a written label.
- **Motion respects the "reduce motion" setting** (the highlighter and hover fades turn off).
- **Dark mode is designed, not inverted:** each token has its own dark value, chosen for contrast on
  the dark background.
