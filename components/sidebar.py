import streamlit as st


PAGES = {
    "Home": "home",
    "AI Assistant": "ai_assistant",
    "Interactive Map": "interactive_map",
    "Artifact Explorer": "artifact_explorer",
    "About": "about"
}


def show_sidebar():

    st.sidebar.markdown(
        """
        <h2 style="text-align:center;">
            ArchAI
        </h2>
        """,
        unsafe_allow_html=True
    )

    st.sidebar.divider()

    if "page" not in st.session_state:
        st.session_state.page = "home"

    for label, value in PAGES.items():

        if st.sidebar.button(
            label,
            use_container_width=True
        ):
            st.session_state.page = value

    st.sidebar.divider()

    st.sidebar.caption(
        "AI Research Assistant\nfor Archaeological Site Analysis"
    )

    return st.session_state.page