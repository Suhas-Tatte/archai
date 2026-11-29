from llm.model import generate_cypher, extract_location_llm
from llm.graph import run_query
from llm.rules import (
    detect_location,
    detect_structure_type,
    is_structure_query,
    extract_entity_phrase
)

import csv
import json
import os
from pathlib import Path
from urllib.parse import quote


# ============================================================
# GITHUB IMAGE CONFIGURATION
# ============================================================

GITHUB_RAW_BASE_URL = os.getenv(
    "GITHUB_RAW_BASE_URL",
    "https://raw.githubusercontent.com/"
    "tahirshafiq398/Archaeology_site_Images_Gujrat/main/"
)


# ============================================================
# COMMON SITE FIELDS
# ============================================================

SITE_FIELDS = """
    s.name AS site_name,
    s.state AS state,
    s.district AS district,
    s.address AS address,
    s.latitude AS latitude,
    s.longitude AS longitude,
    s.gis_accuracy AS gis_accuracy
"""


# ============================================================
# CSV IMAGE FALLBACK INDEX (BUILT ONCE)
# ============================================================

_CSV_IMAGE_MAP = None


def _get_csv_image_map():
    global _CSV_IMAGE_MAP
    if _CSV_IMAGE_MAP is not None:
        return _CSV_IMAGE_MAP

    _CSV_IMAGE_MAP = {
        "by_id": {},
        "by_name": {},
    }

    # Search candidates for images.csv and structures.csv
    repo_root = Path(__file__).resolve().parent.parent
    candidates = [
        repo_root / "data" / "data",
        repo_root / "data" / "dummy_data",
        repo_root.parent / "streamlit" / "data" / "data",
        Path("data/data"),
    ]

    images_path = None
    structures_path = None
    artifacts_path = None
    sites_path = None

    for base in candidates:
        if not images_path and (base / "images.csv").exists():
            images_path = base / "images.csv"
        if not structures_path and (base / "structures.csv").exists():
            structures_path = base / "structures.csv"
        if not artifacts_path and (base / "artifacts.csv").exists():
            artifacts_path = base / "artifacts.csv"
        if not sites_path and (base / "sites.csv").exists():
            sites_path = base / "sites.csv"

    if not images_path:
        return _CSV_IMAGE_MAP

    try:
        with open(images_path, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                eid = (r.get("entity_id") or "").strip()
                path = (r.get("image_path") or "").strip()
                desc = (r.get("image_description") or "").strip()
                if eid and path:
                    url = get_github_image_url(path)
                    _CSV_IMAGE_MAP["by_id"].setdefault(eid, []).append({
                        "image_path": path,
                        "image_description": desc or "Archaeological image",
                        "image_url": url,
                    })
    except Exception as e:
        print(f"Notice: CSV image map load failed: {e}")

    # Map structure names -> images
    if structures_path:
        try:
            with open(structures_path, "r", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    sid = (r.get("structure_id") or "").strip()
                    sname = (r.get("name") or "").strip().lower()
                    if sid and sname and sid in _CSV_IMAGE_MAP["by_id"]:
                        _CSV_IMAGE_MAP["by_name"].setdefault(sname, []).extend(
                            _CSV_IMAGE_MAP["by_id"][sid]
                        )
        except Exception:
            pass

    # Map artifact names -> images
    if artifacts_path:
        try:
            with open(artifacts_path, "r", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    aid = (r.get("artifact_id") or "").strip()
                    aname = (r.get("name") or "").strip().lower()
                    if aid and aname and aid in _CSV_IMAGE_MAP["by_id"]:
                        _CSV_IMAGE_MAP["by_name"].setdefault(aname, []).extend(
                            _CSV_IMAGE_MAP["by_id"][aid]
                        )
        except Exception:
            pass

    # Map site names -> images
    if sites_path:
        try:
            with open(sites_path, "r", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    sid = (r.get("site_id") or "").strip()
                    sname = (r.get("name") or "").strip().lower()
                    if sid and sname and sid in _CSV_IMAGE_MAP["by_id"]:
                        _CSV_IMAGE_MAP["by_name"].setdefault(sname, []).extend(
                            _CSV_IMAGE_MAP["by_id"][sid]
                        )
        except Exception:
            pass

    return _CSV_IMAGE_MAP


# ============================================================
# FETCH LOCATIONS DYNAMICALLY
# ============================================================

def get_all_locations():

    query = """
    MATCH (s:Site)
    RETURN DISTINCT
        s.district AS district,
        s.state AS state,
        s.address AS address
    """

    results = run_query(query)

    locations = set()

    for r in results:

        if r.get("district"):
            locations.add(r["district"])

        if r.get("state"):
            locations.add(r["state"])

        if r.get("address"):
            locations.add(r["address"])

    return list(locations)


# ============================================================
# CONVERT IMAGE PATH TO GITHUB RAW URL
# ============================================================

def get_github_image_url(image_path):

    if not image_path:
        return None

    image_path = str(image_path)

    # Convert Windows path separators if necessary
    image_path = image_path.replace("\\", "/")

    # Remove leading slash
    image_path = image_path.lstrip("/")

    return (
        GITHUB_RAW_BASE_URL.rstrip("/")
        + "/"
        + quote(image_path, safe="/")
    )


# ============================================================
# ESCAPE CYPHER STRING
# ============================================================

def escape_cypher_string(value):

    if value is None:
        return ""

    value = str(value)

    return (
        value
        .replace("\\", "\\\\")
        .replace('"', '\\"')
    )


# ============================================================
# GET STRUCTURE IMAGES
# ============================================================

def get_structure_images(structure_name):

    if not structure_name:
        return []

    safe_name = escape_cypher_string(
        structure_name.strip()
    )

    query = f"""
    MATCH (st:Structure)-[:HAS_IMAGE]->(img:Image)

    WHERE st.name = "{safe_name}" OR toLower(st.name) = toLower("{safe_name}")

    RETURN
        img.image_path AS image_path,
        img.image_description AS image_description
    """

    try:

        results = run_query(query)

        images = []

        for image in results:

            image_path = image.get(
                "image_path"
            )

            if not image_path:
                continue

            images.append(
                {
                    "image_path": image_path,
                    "image_description": image.get(
                        "image_description"
                    ),
                    "image_url": get_github_image_url(
                        image_path
                    )
                }
            )

        if images:
            return images

    except Exception as e:

        print(
            f"Could not retrieve structure images "
            f"for '{structure_name}': {e}"
        )

    # CSV Fallback
    csv_map = _get_csv_image_map()
    lookup = structure_name.strip().lower()
    return csv_map["by_name"].get(lookup, [])


# ============================================================
# GET ARTIFACT IMAGES
# ============================================================

def get_artifact_images(artifact_name):

    if not artifact_name:
        return []

    safe_name = escape_cypher_string(
        artifact_name.strip()
    )

    query = f"""
    MATCH (a:Artifact)-[:HAS_IMAGE]->(img:Image)

    WHERE a.name = "{safe_name}" OR toLower(a.name) = toLower("{safe_name}")

    RETURN
        img.image_path AS image_path,
        img.image_description AS image_description
    """

    try:

        results = run_query(query)

        images = []

        for image in results:

            image_path = image.get(
                "image_path"
            )

            if not image_path:
                continue

            images.append(
                {
                    "image_path": image_path,
                    "image_description": image.get(
                        "image_description"
                    ),
                    "image_url": get_github_image_url(
                        image_path
                    )
                }
            )

        if images:
            return images

    except Exception as e:

        print(
            f"Could not retrieve artifact images "
            f"for '{artifact_name}': {e}"
        )

    # CSV Fallback
    csv_map = _get_csv_image_map()
    lookup = artifact_name.strip().lower()
    return csv_map["by_name"].get(lookup, [])


# ============================================================
# GET SITE IMAGES
# ============================================================

def get_site_images(site_name):

    if not site_name:
        return []

    safe_name = escape_cypher_string(
        site_name.strip()
    )

    query = f"""
    MATCH (s:Site)-[:HAS_IMAGE]->(img:Image)

    WHERE s.name = "{safe_name}" OR toLower(s.name) = toLower("{safe_name}")

    RETURN
        img.image_path AS image_path,
        img.image_description AS image_description
    """

    try:

        results = run_query(query)

        images = []

        for image in results:

            image_path = image.get(
                "image_path"
            )

            if not image_path:
                continue

            images.append(
                {
                    "image_path": image_path,
                    "image_description": image.get(
                        "image_description"
                    ),
                    "image_url": get_github_image_url(
                        image_path
                    )
                }
            )

        if images:
            return images

    except Exception as e:

        print(
            f"Could not retrieve site images "
            f"for '{site_name}': {e}"
        )

    # CSV Fallback
    csv_map = _get_csv_image_map()
    lookup = site_name.strip().lower()
    return csv_map["by_name"].get(lookup, [])


# ============================================================
# GET ALL IMAGES ASSOCIATED WITH A RESULT
# ============================================================

def get_associated_images(result):

    all_images = []

    # --------------------------------------------------------
    # STRUCTURE
    # --------------------------------------------------------

    structure_name = result.get(
        "structure_name"
    )

    if structure_name:

        all_images.extend(
            get_structure_images(
                structure_name
            )
        )

    # --------------------------------------------------------
    # ARTIFACT
    # --------------------------------------------------------

    artifact_name = result.get(
        "artifact_name"
    )

    if artifact_name:

        all_images.extend(
            get_artifact_images(
                artifact_name
            )
        )

    # --------------------------------------------------------
    # SITE
    # --------------------------------------------------------

    site_name = result.get(
        "site_name"
    )

    if site_name:

        all_images.extend(
            get_site_images(
                site_name
            )
        )

    # --------------------------------------------------------
    # REMOVE DUPLICATES
    # --------------------------------------------------------

    unique_images = []

    seen_paths = set()

    for image in all_images:

        image_path = image.get(
            "image_path"
        )

        if not image_path:
            continue

        if image_path in seen_paths:
            continue

        seen_paths.add(
            image_path
        )

        unique_images.append(
            image
        )

    return unique_images


# ============================================================
# ENRICH RESULTS WITH IMAGES
# ============================================================

def enrich_results_with_images(results):

    if not results:
        return results

    enriched_results = []

    for original_result in results:

        result = dict(
            original_result
        )

        # ----------------------------------------------------
        # Normalize possible artifact aliases
        # ----------------------------------------------------

        if (
            not result.get("artifact_name")
            and result.get("name")
        ):

            # Only treat "name" as artifact name when
            # there is no structure name and the result
            # contains artifact-related fields.

            if (
                not result.get("structure_name")
                and (
                    result.get("artifact_type")
                    or result.get("artifact_description")
                    or result.get("type")
                )
            ):

                result["artifact_name"] = result.get(
                    "name"
                )

        # ----------------------------------------------------
        # Normalize artifact fields
        # ----------------------------------------------------

        if (
            result.get("artifact_name")
            and not result.get("artifact_type")
            and result.get("type")
        ):

            result["artifact_type"] = result.get(
                "type"
            )

        if (
            result.get("artifact_name")
            and not result.get("artifact_description")
            and result.get("description")
        ):

            result["artifact_description"] = result.get(
                "description"
            )

        # ----------------------------------------------------
        # Automatically retrieve images
        # ----------------------------------------------------

        result["images"] = get_associated_images(
            result
        )

        enriched_results.append(
            result
        )

    return enriched_results


# ============================================================
# MAIN QA FUNCTION
# ============================================================

def ask_question(
    question,
    verbose=True
):

    if verbose:

        print(
            "\n=============================="
        )

        print(
            "Question:",
            question
        )

    # ========================================================
    # STEP 1 — GET LOCATIONS
    # ========================================================

    locations = get_all_locations()

    # ========================================================
    # STEP 2 — DETECT INTENT
    # ========================================================

    location = detect_location(
        question,
        locations
    )

    structure_type = detect_structure_type(
        question
    )

    entity = extract_entity_phrase(
        question
    )

    # ========================================================
    # STEP 3 — LLM LOCATION FALLBACK
    # ========================================================

    llm_location = None

    if not location:

        llm_location = extract_location_llm(
            question
        )

    # ========================================================
    # CASE 1 — LOCATION + STRUCTURE TYPE
    # ========================================================

    if (
        location
        and structure_type
        and is_structure_query(question)
    ):

        safe_location = escape_cypher_string(
            location.lower()
        )

        safe_structure_type = escape_cypher_string(
            structure_type.lower()
        )

        cypher = f"""
        MATCH (s:Site)-[:HAS_STRUCTURE]->(st:Structure)

        WHERE (
            toLower(s.district) CONTAINS "{safe_location}"
            OR toLower(s.state) CONTAINS "{safe_location}"
            OR toLower(s.address) CONTAINS "{safe_location}"
        )

        AND (
            toLower(st.type) CONTAINS "{safe_structure_type}"
            OR toLower(s.name) CONTAINS "{safe_structure_type}"
        )

        RETURN DISTINCT
            {SITE_FIELDS},
            st.name AS structure_name,
            st.type AS structure_type
        """

    # ========================================================
    # CASE 2 — LOCATION ONLY
    # ========================================================

    elif (
        location
        and is_structure_query(question)
    ):

        safe_location = escape_cypher_string(
            location.lower()
        )

        cypher = f"""
        MATCH (s:Site)-[:HAS_STRUCTURE]->(st:Structure)

        WHERE (
            toLower(s.district) CONTAINS "{safe_location}"
            OR toLower(s.state) CONTAINS "{safe_location}"
            OR toLower(s.address) CONTAINS "{safe_location}"
        )

        RETURN DISTINCT
            {SITE_FIELDS},
            st.name AS structure_name,
            st.type AS structure_type
        """

    # ========================================================
    # CASE 3 — ENTITY / STRUCTURE SEARCH
    # ========================================================

    elif (
        entity
        and is_structure_query(question)
    ):

        safe_entity = escape_cypher_string(
            entity.lower()
        )

        cypher = f"""
        MATCH (s:Site)-[:HAS_STRUCTURE]->(st:Structure)

        WHERE (
            toLower(s.name) CONTAINS "{safe_entity}"
            OR toLower(s.address) CONTAINS "{safe_entity}"
        )

        RETURN DISTINCT
            {SITE_FIELDS},
            st.name AS structure_name,
            st.type AS structure_type
        """

    # ========================================================
    # CASE 4 — LLM LOCATION + STRUCTURE TYPE
    # ========================================================

    elif (
        llm_location
        and structure_type
    ):

        safe_location = escape_cypher_string(
            llm_location.lower()
        )

        safe_structure_type = escape_cypher_string(
            structure_type.lower()
        )

        cypher = f"""
        MATCH (s:Site)-[:HAS_STRUCTURE]->(st:Structure)

        WHERE (
            toLower(s.district) CONTAINS "{safe_location}"
            OR toLower(s.state) CONTAINS "{safe_location}"
            OR toLower(s.address) CONTAINS "{safe_location}"
        )

        AND (
            toLower(st.type) CONTAINS "{safe_structure_type}"
            OR toLower(s.name) CONTAINS "{safe_structure_type}"
        )

        RETURN DISTINCT
            {SITE_FIELDS},
            st.name AS structure_name,
            st.type AS structure_type
        """

    # ========================================================
    # CASE 5 — FULL LLM FALLBACK
    # ========================================================

    else:

        cypher = generate_cypher(
            question
        )

        if verbose:

            print(
                "RAW CYPHER:"
            )

            print(
                repr(cypher)
            )

    # ========================================================
    # PRINT CYPHER
    # ========================================================

    if verbose:

        print(
            "\nGenerated Cypher:\n"
        )

        print(
            cypher
        )

    # ========================================================
    # RUN QUERY
    # ========================================================

    try:

        result = run_query(
            cypher
        )

        # ====================================================
        # AUTOMATIC IMAGE ENRICHMENT
        # ====================================================

        if result:

            result = enrich_results_with_images(
                result
            )

        # ====================================================
        # SAVE LOG
        # ====================================================

        if verbose:

            with open(
                "query_output_log.txt",
                "a",
                encoding="utf-8"
            ) as log_file:

                log_file.write(
                    "\n"
                )

                log_file.write(
                    "=" * 100
                )

                log_file.write(
                    "\n"
                )

                log_file.write(
                    f"QUESTION: {question}\n\n"
                )

                log_file.write(
                    "GENERATED CYPHER:\n\n"
                )

                log_file.write(
                    cypher
                )

                log_file.write(
                    "\n\n"
                )

                log_file.write(
                    "RESULT:\n\n"
                )

                log_file.write(
                    json.dumps(
                        result,
                        indent=4,
                        ensure_ascii=False,
                        default=str
                    )
                )

                log_file.write(
                    "\n"
                )

                log_file.write(
                    "=" * 100
                )

                log_file.write(
                    "\n"
                )

        # ====================================================
        # RETURN RESULT
        # ====================================================

        if result:

            if verbose:

                print(
                    "\nResult:\n"
                )

                print(
                    json.dumps(
                        result,
                        indent=4,
                        ensure_ascii=False,
                        default=str
                    )
                )

            return result

        else:

            if verbose:

                print(
                    f"⚠️ No data found for "
                    f"'{question}' in the database."
                )

            return []

    # ========================================================
    # ERROR HANDLING
    # ========================================================

    except Exception as e:

        print(
            f"ERROR while processing "
            f"'{question}': {e}"
        )

        return []


# ============================================================
# LLM-ONLY QA FUNCTION
# ============================================================

def ask_question_llm(
    question,
    verbose=True,
    return_cypher=False
):

    if verbose:

        print(
            "\n=============================="
        )

        print(
            "Question:",
            question
        )

    cypher = generate_cypher(
        question
    )

    if verbose:

        print(
            "\nGenerated Cypher:\n"
        )

        print(
            cypher
        )

    try:

        result = run_query(
            cypher
        )

        if result:

            result = enrich_results_with_images(
                result
            )

        if verbose:

            print(
                "\nResult:\n"
            )

            if result:

                print(
                    json.dumps(
                        result,
                        indent=4,
                        ensure_ascii=False,
                        default=str
                    )
                )

            else:

                print(
                    "⚠️ No data found."
                )

        if return_cypher:

            return result, cypher

        return result

    except Exception as e:

        print(
            f"ERROR while processing "
            f"'{question}': {e}"
        )

        if return_cypher:

            return [], cypher

        return []
