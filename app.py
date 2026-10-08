import streamlit as st

from helpers import nav, theme

st.set_page_config(
    page_title="Kovela Analytics",
    page_icon="assets/kovela-mark.svg",
    layout="wide",
    initial_sidebar_state="auto",  # open on computers, closed on phones
)
# full logo in the sidebar; just the K mark in the corner when the sidebar is closed
st.logo("assets/kovela-logo.svg", icon_image="assets/kovela-mark.svg", size="large")
theme.apply()  # Kovela fonts, colours and card styles for every page

conn = st.connection("kovela", type="sql")  # login details come from .streamlit/secrets.toml
page = nav.sidebar(conn)  # the menu lives in helpers/nav.py
page.run()
