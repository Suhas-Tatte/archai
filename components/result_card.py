import streamlit as st

from components.image_service import get_images


def show_result_card(result, description=""):

    with st.container(border=True):

        col1, col2 = st.columns([1, 2])

        with col1:

            images = []

            if "structure_name" in result:
                images = get_images(result["structure_name"])

            if images:

                st.image(
                    images[0],
                    use_container_width=True
                )

            else:

                st.image(
                    "https://placehold.co/400x250?text=No+Image",
                    use_container_width=True
                )

        with col2:

            st.subheader(
                result.get(
                    "structure_name",
                    "Unknown Structure"
                )
            )

            if description:

                st.info(description)

            st.write(
                f"**Site:** {result.get('site_name','-')}"
            )

            st.write(
                f"**Type:** {result.get('structure_type','-')}"
            )

            st.write(
                f"**District:** {result.get('district','-')}"
            )

            st.write(
                f"**State:** {result.get('state','-')}"
            )

            st.write(
                f"**Latitude:** {result.get('latitude','-')}"
            )

            st.write(
                f"**Longitude:** {result.get('longitude','-')}"
            )

            col_btn1, col_btn2 = st.columns(2)

            with col_btn1:

                if len(images) > 1:

                    with st.expander("View Images"):

                        cols = st.columns(3)

                        for i, image in enumerate(images):

                            with cols[i % 3]:

                                st.image(
                                    image,
                                    use_container_width=True
                                )

            with col_btn2:

                if st.button(
                    "View on Map",
                    key=result.get("structure_name")
                ):

                    st.session_state.search_results = [result]
                    st.session_state.page = "interactive_map"
                    st.rerun()

        st.divider()