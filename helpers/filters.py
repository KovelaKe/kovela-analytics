"""The controls at the top of the sales pages: which period and which branch."""

import datetime as dt
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from html import escape as esc

from helpers import client
from helpers import components as ui
from helpers.format import long_date, short_date

ALL = "All branches"
PRESETS = {"30 days": 30, "90 days": 90, "All time": None, "Custom": "custom"}


@dataclass
class Filters:
    start: dt.date
    end: dt.date
    first_day: dt.date        # first and last day with any data
    last_day: dt.date
    branch: str               # short name, or ALL
    branches: pd.DataFrame    # every branch: source_id, branch_name, short
    preset: str

    @property
    def days(self):
        return (self.end - self.start).days + 1

    # The same number of days just before the chosen period, used for comparisons
    @property
    def prev_end(self):
        return self.start - dt.timedelta(days=1)

    @property
    def prev_start(self):
        return self.prev_end - dt.timedelta(days=self.days - 1)

    @property
    def has_previous(self):
        """Only compare when the whole previous period is covered by data."""
        return self.prev_start >= self.first_day

    @property
    def all_ids(self):
        return self.branches["source_id"].tolist()

    @property
    def branch_ids(self):
        if self.branch == ALL:
            return self.all_ids
        return self.branches.loc[self.branches["short"] == self.branch, "source_id"].tolist()

    @property
    def period_label(self):
        """'last 90 days' or '4 May – 1 Aug 2026'."""
        if self.preset in ("30 days", "90 days"):
            return f"last {self.preset}"
        return f"{short_date(self.start)} – {long_date(self.end)}"

    @property
    def period_phrase(self):
        """'in the last 90 days' or 'from 1 Feb to 1 Aug 2026' - to finish a sentence."""
        if self.preset in ("30 days", "90 days"):
            return f"in the last {self.preset}"
        return f"from {short_date(self.start)} to {long_date(self.end)}"

    @property
    def compare_label(self):
        return f"previous {self.days} days"


def reset_branch_chart():
    """Clear the click-selection on the branch chart by giving it a fresh key."""
    st.session_state["branch_chart_round"] = st.session_state.get("branch_chart_round", 0) + 1


def controls(conn):
    """Draw the period and branch pickers and return what's been chosen."""
    branches = conn.query("SELECT source_id, branch_name FROM raw.branches ORDER BY branch_code", ttl=600)
    branches["short"] = branches["branch_name"].map(client.short_branch)
    span = conn.query(
        """
        SELECT MIN(sale_at AT TIME ZONE 'UTC')::date AS first_day,
               MAX(sale_at AT TIME ZONE 'UTC')::date AS last_day
        FROM raw.sales
        """,
        ttl=600,
    )
    first_day = pd.Timestamp(span["first_day"][0]).date()
    last_day = pd.Timestamp(span["last_day"][0]).date()

    row = st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="bottom", gap="small")
    with row:
        preset = st.pills(
            "Period", list(PRESETS), default="90 days", required=True, key="period", label_visibility="collapsed"
        )
        st.selectbox(
            "Branch",
            [ALL, *branches["short"]],
            key="branch",
            on_change=reset_branch_chart,
            label_visibility="collapsed",
            width=170,
        )

    if preset == "Custom":
        picked = st.date_input(
            "Dates",
            value=(first_day, last_day),
            min_value=first_day,
            max_value=last_day,
            format="DD/MM/YYYY",
            label_visibility="collapsed",
            width=260,
        )
        if len(picked) != 2:
            st.stop()  # wait until both dates are picked
        start, end = picked
    else:
        days = PRESETS[preset]
        end = last_day
        start = first_day if days is None else max(first_day, end - dt.timedelta(days=days - 1))

    return Filters(
        start=start,
        end=end,
        first_day=first_day,
        last_day=last_day,
        branch=st.session_state.get("branch", ALL),
        branches=branches,
        preset=preset,
    )


def page_top(conn, title):
    """The top of every page: eyebrow and title on the left, pickers on the right."""
    head, picker = st.columns([1, 1.35], vertical_alignment="bottom")
    with picker:
        f = controls(conn)
    with head:
        # the client's name is in the sidebar, so the eyebrow just says what's being shown
        scope = "All branches" if f.branch == ALL else f"{esc(f.branch)} branch"
        st.html(ui.page_header(f"<b>{scope}</b> · {short_date(f.start)} – {long_date(f.end)}", title))
    return f
