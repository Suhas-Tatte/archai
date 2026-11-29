import streamlit as st
import pandas as pd

from llm.main import ask_question, get_associated_images
from components.map_service import render_archai_map


def show():

    # ==================================================
    # SESSION STATE INITIALIZATION
    # ==================================================

    if "search_results" not in st.session_state:
        st.session_state.search_results = None

    if "search_query" not in st.session_state:
        st.session_state.search_query = ""

    # ==================================================
    # HEADER
    # ==================================================

    st.title("🏛️ ArchAI")

    st.markdown(
        """
        ### AI Research Assistant for Archaeological Site Analysis

        Explore archaeological sites, structures, artifacts,
        locations, descriptions, and associated images using
        AI and Knowledge Graphs.
        """
    )

    st.divider()

    # ==================================================
    # ASK QUESTION
    # ==================================================

    st.subheader("🔍 Ask ArchAI")

    question = st.text_input(
        "Ask your archaeological question",
        placeholder="e.g. Show structures in Ahmedabad",
        key="question"
    )

    col_btn_run, col_btn_clear = st.columns([4, 1])

    with col_btn_run:
        analyze = st.button(
            "Analyze",
            type="primary",
            use_container_width=True
        )

    with col_btn_clear:
        clear = st.button(
            "Clear",
            use_container_width=True
        )

    if clear:
        st.session_state.search_results = None
        st.session_state.search_query = ""
        st.rerun()

    # ==================================================
    # PROCESS QUESTION (RUNS ON ANALYZE CLICK)
    # ==================================================

    if analyze:

        if not question.strip():
            st.warning("Please enter an archaeological question first.")
            return

        with st.spinner("ArchAI is analyzing the archaeological data..."):
            try:
                results = ask_question(
                    question,
                    verbose=False
                )
                st.session_state.search_results = results
                st.session_state.search_query = question
            except Exception as e:
                st.error(f"Something went wrong: {e}")
                return

    # ==================================================
    # EXPLORE MAP BEFORE SEARCHING (WHEN NO ACTIVE RESULTS)
    # ==================================================

    if st.session_state.search_results is None:

        st.write("")

        show_explore_map = st.toggle(
            "🗺️ Open Interactive Map & Nearby Explorer",
            value=False,
            key="explore_map_toggle"
        )

        if show_explore_map:

            st.caption(
                "Explore all archaeological sites across Gujarat and India on the interactive map. "
                "Click anywhere on the map or adjust the radius to discover nearby monuments, stepwells, temples, and artifacts."
            )

            render_archai_map(
                search_results=None,
                height=660
            )

    # ==================================================
    # RESULTS (PERSISTED ACROSS TOGGLES & WIDGET RERUNS)
    # ==================================================

    if st.session_state.search_results is not None:

        results = st.session_state.search_results
        active_q = st.session_state.search_query or question

        st.divider()

        st.subheader("📋 Results")

        if not results:

            st.warning(
                f"No data found for: **{active_q}**"
            )

            return

        st.success(
            f"Found **{len(results)}** result(s) for **{active_q}**."
        )

        # ==================================================
        # RESULT CARDS
        # ==================================================

        for index, result in enumerate(results):

            with st.container(border=True):

                # --------------------------------------------------
                # RESULT TITLE
                # --------------------------------------------------

                st.markdown(
                    f"## Result {index + 1}"
                )

                # --------------------------------------------------
                # BASIC INFORMATION
                # --------------------------------------------------

                col1, col2 = st.columns(2)

                with col1:

                    if result.get("site_name"):
                        st.markdown(f"**Site:** {result.get('site_name')}")

                    if result.get("state"):
                        st.markdown(f"**State:** {result.get('state')}")

                    if result.get("district"):
                        st.markdown(f"**District:** {result.get('district')}")

                    if result.get("address"):
                        st.markdown(f"**Address:** {result.get('address')}")

                with col2:

                    if result.get("structure_name"):
                        st.markdown(f"**Structure:** {result.get('structure_name')}")

                    if result.get("structure_type"):
                        st.markdown(f"**Structure Type:** {result.get('structure_type')}")

                    if result.get("latitude") is not None:
                        st.markdown(f"**Latitude:** {result.get('latitude')}")

                    if result.get("longitude") is not None:
                        st.markdown(f"**Longitude:** {result.get('longitude')}")

                # ==================================================
                # IMAGES
                # ==================================================

                images = result.get("images", [])
                if not images:
                    images = get_associated_images(result)

                if images:

                    st.markdown("---")

                    st.markdown("### 🖼️ Associated Images")

                    image_columns = st.columns(
                        min(len(images), 3)
                    )

                    for image_index, image in enumerate(images):

                        image_url = image.get("image_url")
                        image_description = image.get(
                            "image_description",
                            "Archaeological image"
                        )

                        if image_url:

                            with image_columns[image_index % 3]:

                                try:
                                    st.image(
                                        image_url,
                                        caption=image_description,
                                        use_container_width=True
                                    )
                                except Exception:
                                    st.warning("Unable to load image.")

                else:

                    st.markdown("### 🖼️ Associated Images")
                    st.info("No associated images were found.")

        # ==================================================
        # DATA TABLE
        # ==================================================

        st.divider()

        st.subheader("📊 Data")

        try:

            table_results = []

            for result in results:

                row = dict(result)
                row.pop("images", None)
                row.pop("gis_accuracy", None)
                table_results.append(row)

            dataframe = pd.DataFrame(table_results)

            st.dataframe(
                dataframe,
                use_container_width=True,
                hide_index=True
            )

        except Exception as e:

            st.warning(f"Could not create data table: {e}")

        # ==================================================
        # INTERACTIVE MAP & NEARBY SITES (WITH TOGGLE)
        # ==================================================

        st.divider()

        map_header_col, map_toggle_col = st.columns([3, 1])

        with map_header_col:
            st.subheader("🗺️ Archaeological Site Map & Nearby Discovery")

        with map_toggle_col:
            show_results_map = st.toggle(
                "Show Map & Nearby",
                value=True,
                key="results_map_toggle"
            )

        if show_results_map:

            st.caption(
                "Interactive Leaflet map powered by ArchAI. Search results are plotted on the map. "
                "Click anywhere on the map or click **'📍 Find Nearby'** to explore surrounding archaeological sites within your chosen radius."
            )

            render_archai_map(
                search_results=results,
                height=680
            )

        # ==================================================
        # END
        # ==================================================

        st.divider()

        st.caption(
            "ArchAI — AI-powered archaeological knowledge exploration"
        )
