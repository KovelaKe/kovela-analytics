"""The Kovela sidebar: every page in the app, grouped by section, in build order.

To add a page, create its file in views/. The menu picks it up automatically;
until then it shows as "Soon".
"""

from html import escape as esc
from pathlib import Path

import pandas as pd
import streamlit as st

from helpers import client
from helpers.format import long_date

ROOT = Path(__file__).parent.parent

# section -> pages: (file, title, icon)
MENU = {
    "Sales": [
        ("views/sales_overview.py", "Sales overview", ":material/payments:"),
        ("views/products_profit.py", "Products & profit", ":material/medication:"),
        ("views/customers.py", "Customers", ":material/groups:"),
    ],
    "Inventory": [
        ("views/stock_levels.py", "Stock levels", ":material/inventory_2:"),
        ("views/expiry_risk.py", "Expiry risk", ":material/event_busy:"),
        ("views/stock_loss.py", "Stock loss", ":material/report:"),
        ("views/branch_transfers.py", "Branch transfers", ":material/swap_horiz:"),
    ],
    "Purchasing": [
        ("views/suppliers.py", "Suppliers", ":material/local_shipping:"),
    ],
    "AI": [
        ("views/ask_kovela.py", "Ask Kovela", ":material/auto_awesome:"),
    ],
}


def _coming_soon():
    st.html(
        '<div class="k-eyebrow">Coming soon</div><h1 class="k-title">This page is on its way</h1>'
        '<p class="k-brief-body" style="margin-top:1rem">Pick a page from the menu on the left.</p>'
    )


def sidebar(conn):
    """Draw the menu and return the page to show."""
    pages, soon = {}, {}
    for items in MENU.values():
        for file, title, icon in items:
            # the same web address before and after a page is built, e.g. /stock-levels
            slug = Path(file).stem.replace("_", "-")
            if (ROOT / file).exists():
                pages[file] = st.Page(file, title=title, icon=icon, url_path=slug)
            else:
                # a placeholder, so the menu can show it greyed out
                soon[file] = st.Page(_coming_soon, title=title, icon=icon, url_path=slug)
    current = st.navigation([*pages.values(), *soon.values()], position="hidden")

    info = conn.query(
        """
        SELECT COUNT(DISTINCT branch_source_id) AS branches,
               MAX(sale_at AT TIME ZONE 'UTC')  AS latest
        FROM raw.sales
        """,
        ttl=600,
    ).iloc[0]
    latest = pd.Timestamp(info["latest"])

    # Streamlit doesn't label the current page's link, so find it by its address
    here = f'[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"][href="{current.url_path}"]'
    st.html(
        f"<style>{here}{{background:rgba(146,112,234,.22)}}"
        f"{here} p{{color:#FFFFFF !important;font-weight:600 !important}}"
        f'{here} [data-testid="stIconMaterial"]{{color:#FFD60A !important}}'
        f'{here}::before{{content:"";position:absolute;left:-1rem;top:22%;bottom:22%;width:3px;'
        "border-radius:0 3px 3px 0;background:#FFD60A}</style>"
    )

    with st.sidebar:
        tag = '<span class="k-demo">Demo</span>' if client.DEMO else ""
        st.html(
            '<div class="k-client">'
            f'<div class="k-client-label">Client{tag}</div>'
            f'<div class="k-client-name">{esc(client.NAME)}</div>'
            f'<div class="k-client-meta">{int(info["branches"])} branches</div>'
            "</div>"
        )
        for section, items in MENU.items():
            st.html(f'<div class="k-nav-section">{esc(section)}</div>')
            for file, title, icon in items:
                if file in pages:
                    st.page_link(pages[file], label=title, icon=icon, width="stretch")
                else:
                    st.page_link(soon[file], label=title, icon=icon, width="stretch", disabled=True)

        st.html(
            '<div class="k-nav-foot">'
            f'<div class="k-client-label">Latest sale</div>'
            f'<div class="k-client-meta">{long_date(latest)} · {latest:%H:%M}</div>'
            "</div>"
        )
        if st.button("Refresh data", icon=":material/refresh:", type="tertiary", key="refresh_data"):
            st.cache_data.clear()  # forget saved answers so every chart asks the database again
            st.rerun()

    return current
