import streamlit as st

from views.single_page import show

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="ArchAI",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --------------------------------------------------
# SHOW SINGLE PAGE
# --------------------------------------------------

show()
