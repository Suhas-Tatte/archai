from graph_layer.graph_service import GraphService
from dotenv import load_dotenv
import os

load_dotenv()

graph = GraphService(
    os.getenv("NEO4J_URI"),
    os.getenv("NEO4J_USERNAME"),
    os.getenv("NEO4J_PASSWORD")
)

GITHUB_RAW = (
    "https://raw.githubusercontent.com/"
    "tahirshafiq398/Archaeology_site_Images_Gujrat/main/"
)


def get_images(structure_name):

    query = """
    MATCH (st:Structure)-[:HAS_IMAGE]->(img:Image)

    WHERE st.name=$name

    RETURN img.image_path AS image_path
    """

    result = graph.run_query(
        query,
        {"name": structure_name}
    )

    images = []

    for row in result:

        images.append(
            GITHUB_RAW + row["image_path"]
        )

    return images