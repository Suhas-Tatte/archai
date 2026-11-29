import csv
import json
import logging
import math
import os
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

logger = logging.getLogger(__name__)

# --------------------------------------------------
# CANDIDATE PATHS FOR DATA
# --------------------------------------------------

_CURRENT_DIR = Path(__file__).resolve().parent
_REPO_DIR = _CURRENT_DIR.parent
_WORKSPACE_DIR = _REPO_DIR.parent

_DATA_DIRS = [
    _REPO_DIR / "data",
    _WORKSPACE_DIR / "archai" / "data",
    _WORKSPACE_DIR / "streamlit" / "data",
    Path("data"),
]


def _find_csv(subpath: str) -> Path | None:
    """Search candidate directories for a CSV file."""
    for base in _DATA_DIRS:
        candidate = base / subpath
        if candidate.exists():
            return candidate
    return None


def _parse_float(val):
    if val is None:
        return None
    raw = str(val).strip()
    if not raw or raw.lower() == "null":
        return None
    try:
        f = float(raw)
        return None if math.isnan(f) else f
    except (ValueError, TypeError):
        return None


def _clean_str(val):
    if val is None:
        return ""
    s = str(val).strip()
    return "" if s.lower() == "null" else s


# --------------------------------------------------
# LOAD AND ENRICH ALL SITES (CACHED)
# --------------------------------------------------

@st.cache_data(show_spinner=False)
def load_all_archaeological_sites():
    """
    Loads all archaeological sites from CSV (sites.csv) and enriches
    with structures (structures.csv) and artifacts (artifacts.csv).
    """
    sites_path = _find_csv("data/sites.csv") or _find_csv("dummy_data/sites.csv")
    if not sites_path:
        logger.warning("No sites.csv found in expected candidate locations.")
        return []

    sites_by_id = {}
    sites_list = []

    try:
        with open(sites_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                lat = _parse_float(row.get("latitude"))
                lng = _parse_float(row.get("longitude"))
                if lat is None or lng is None:
                    continue

                site_id = _clean_str(row.get("site_id"))
                site_dict = {
                    "site_id": site_id,
                    "name": _clean_str(row.get("name")) or "Unnamed Site",
                    "address": _clean_str(row.get("address")),
                    "district": _clean_str(row.get("district")),
                    "state": _clean_str(row.get("state")),
                    "latitude": lat,
                    "longitude": lng,
                    "gis_accuracy": _clean_str(row.get("gis_accuracy")),
                    "structures": [],
                    "artifacts": [],
                }
                if site_id:
                    sites_by_id[site_id] = site_dict
                sites_list.append(site_dict)
    except Exception as e:
        logger.error(f"Error loading sites.csv: {e}")
        return []

    # Enrich with structures.csv
    struct_path = _find_csv("data/structures.csv") or _find_csv("dummy_data/structures.csv")
    if struct_path:
        try:
            with open(struct_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    sid = _clean_str(row.get("site_id"))
                    if sid in sites_by_id:
                        s_name = _clean_str(row.get("name"))
                        s_type = _clean_str(row.get("type"))
                        s_desc = _clean_str(row.get("description"))
                        if s_name:
                            sites_by_id[sid]["structures"].append({
                                "name": s_name,
                                "type": s_type,
                                "description": s_desc,
                            })
        except Exception as e:
            logger.warning(f"Could not load structures.csv: {e}")

    # Enrich with artifacts.csv
    art_path = _find_csv("data/artifacts.csv") or _find_csv("dummy_data/artifacts.csv")
    if art_path:
        try:
            with open(art_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    sid = _clean_str(row.get("site_id"))
                    if sid in sites_by_id:
                        a_name = _clean_str(row.get("name"))
                        a_type = _clean_str(row.get("type"))
                        a_desc = _clean_str(row.get("description"))
                        if a_name:
                            sites_by_id[sid]["artifacts"].append({
                                "name": a_name,
                                "type": a_type,
                                "description": a_desc,
                            })
        except Exception as e:
            logger.warning(f"Could not load artifacts.csv: {e}")

    # Optional Neo4j enrichment
    try:
        uri = os.getenv("NEO4J_URI")
        user = os.getenv("NEO4J_USERNAME")
        pw = os.getenv("NEO4J_PASSWORD")
        if uri and user and pw:
            from graph_layer.graph_service import GraphService
            graph = GraphService(uri, user, pw)
            try:
                struct_query = """
                MATCH (s:Site)-[:HAS_STRUCTURE]->(st:Structure)
                RETURN s.id AS site_id, st.name AS name, st.type AS type, st.description AS description
                """
                for r in graph.run_query(struct_query):
                    sid = r.get("site_id")
                    if sid in sites_by_id:
                        exists = any(st["name"] == r.get("name") for st in sites_by_id[sid]["structures"])
                        if not exists and r.get("name"):
                            sites_by_id[sid]["structures"].append({
                                "name": r.get("name"),
                                "type": r.get("type") or "",
                                "description": r.get("description") or "",
                            })
            finally:
                graph.close()
    except Exception:
        pass

    return sites_list


# --------------------------------------------------
# MAP HTML BUILDER (NO API KEYS REQUIRED, FULL BORDERS)
# --------------------------------------------------

def build_archai_map_html(search_results=None, initial_radius_km=10):
    """
    Generates a standalone Leaflet HTML page containing the Map and
    Nearby features from Archai, fully styled using Streamlit's dark theme
    and palette (#0E1117, #262730, #FF4B4B, #FFA726).
    Uses high-quality OpenStreetMap / Esri map tiles showing full borders,
    state lines, district boundaries, and cities with zero API key requirement.
    """
    all_sites = load_all_archaeological_sites()

    clean_search_sites = []
    if search_results:
        for r in search_results:
            lat = _parse_float(r.get("latitude"))
            lng = _parse_float(r.get("longitude"))
            if lat is None or lng is None:
                continue
            clean_search_sites.append({
                "site_name": r.get("site_name") or r.get("name") or "Search Result Site",
                "structure_name": r.get("structure_name") or "",
                "structure_type": r.get("structure_type") or "",
                "artifact_name": r.get("artifact_name") or "",
                "artifact_type": r.get("artifact_type") or "",
                "district": r.get("district") or "",
                "state": r.get("state") or "",
                "address": r.get("address") or "",
                "latitude": lat,
                "longitude": lng,
            })

    all_sites_json = json.dumps(all_sites, ensure_ascii=False)
    search_sites_json = json.dumps(clean_search_sites, ensure_ascii=False)

    html_content = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ArchAI Interactive Map & Nearby</title>
  <link
    rel="stylesheet"
    href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
    integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY="
    crossorigin=""
  />
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Source+Sans+Pro:wght@400;600;700&display=swap" rel="stylesheet" />
  <style>
    /* ==================================================
       STREAMLIT THEME & COLORING FOR ARCHAI MAP
       ================================================== */
    :root {{
      --sidebar-width: 380px;
      --header-height: 52px;
      --bg-dark: #0E1117;
      --bg-card: #262730;
      --bg-card-hover: #2E323D;
      --bg-sidebar: #161922;
      --border: rgba(250, 250, 250, 0.12);
      --accent: #FF4B4B;             /* Streamlit Primary Red */
      --accent-hover: #FF3333;
      --orange: #FFA726;             /* ArchAI Nearby Amber */
      --orange-soft: rgba(255, 167, 38, 0.15);
      --text-primary: #FAFAFA;
      --text-secondary: #A3A8B8;
      --text-muted: #808495;
      --tag-structure-bg: rgba(59, 130, 246, 0.18);
      --tag-structure-text: #93C5FD;
      --tag-artifact-bg: rgba(168, 85, 247, 0.18);
      --tag-artifact-text: #D8B4FE;
      --radius: 8px;
      --radius-sm: 6px;
      --font-family: 'Source Sans Pro', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }}

    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
      font-family: var(--font-family);
      background: var(--bg-dark);
      color: var(--text-primary);
      overflow: hidden;
      height: 100vh;
      width: 100vw;
    }}

    /* ===== MAP HEADER CONTROLS ===== */
    header {{
      height: var(--header-height);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 0 16px;
      background: var(--bg-sidebar);
      border-bottom: 1px solid var(--border);
      z-index: 1000;
      position: relative;
    }}
    .header-left {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    .brand {{
      font-weight: 700;
      font-size: 16px;
      color: var(--accent);
      display: flex;
      align-items: center;
      gap: 6px;
      white-space: nowrap;
    }}
    .header-actions {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: nowrap;
    }}
    .header-btn {{
      padding: 6px 12px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
      background: var(--bg-card);
      color: var(--text-primary);
      font-size: 13px;
      font-weight: 600;
      font-family: var(--font-family);
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 6px;
      transition: all 0.2s ease;
      white-space: nowrap;
    }}
    .header-btn:hover {{
      background: var(--bg-card-hover);
      border-color: rgba(255, 255, 255, 0.25);
      transform: translateY(-1px);
    }}
    .header-btn.primary {{
      background: var(--accent);
      border-color: var(--accent);
      color: #FFFFFF;
    }}
    .header-btn.primary:hover {{
      background: var(--accent-hover);
    }}
    .header-btn.nearby-highlight {{
      background: var(--orange-soft);
      border-color: rgba(255, 167, 38, 0.4);
      color: var(--orange);
    }}
    .header-btn.nearby-highlight:hover {{
      background: rgba(255, 167, 38, 0.25);
    }}

    .status-badge {{
      font-size: 12px;
      color: var(--text-secondary);
      background: rgba(255, 255, 255, 0.05);
      padding: 4px 10px;
      border-radius: 12px;
      border: 1px solid var(--border);
      white-space: nowrap;
    }}

    /* ===== MAIN LAYOUT ===== */
    .map-wrapper {{
      position: relative;
      height: calc(100vh - var(--header-height));
      width: 100%;
      background: var(--bg-dark);
    }}
    #map {{
      height: 100%;
      width: 100%;
      background: #1b1e23;
      z-index: 1;
    }}

    /* Clean map borders styling */
    .leaflet-tile-pane {{
      opacity: 0.96;
    }}

    /* ===== NEARBY SIDEBAR ===== */
    #nearby-sidebar {{
      position: absolute;
      top: 0;
      right: 0;
      width: var(--sidebar-width);
      max-width: 90vw;
      height: 100%;
      background: var(--bg-sidebar);
      border-left: 1px solid var(--border);
      z-index: 950;
      transform: translateX(100%);
      transition: transform 0.35s cubic-bezier(0.4, 0, 0.2, 1);
      display: flex;
      flex-direction: column;
      box-shadow: -6px 0 24px rgba(0, 0, 0, 0.45);
    }}
    #nearby-sidebar.open {{
      transform: translateX(0);
    }}

    .sidebar-header {{
      padding: 14px 16px;
      border-bottom: 1px solid var(--border);
      background: var(--bg-card);
      flex-shrink: 0;
    }}
    .sidebar-title-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 8px;
    }}
    .sidebar-title {{
      font-size: 15px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 8px;
      color: var(--text-primary);
    }}
    .sidebar-title .dot {{
      width: 8px;
      height: 8px;
      background: var(--orange);
      border-radius: 50%;
      display: inline-block;
      animation: pulse-dot 2s infinite;
    }}
    @keyframes pulse-dot {{
      0%, 100% {{ opacity: 1; transform: scale(1); }}
      50% {{ opacity: 0.35; transform: scale(0.8); }}
    }}
    .sidebar-close {{
      width: 28px;
      height: 28px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
      background: transparent;
      color: var(--text-secondary);
      font-size: 15px;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: all 0.2s;
    }}
    .sidebar-close:hover {{
      background: rgba(255, 75, 75, 0.15);
      color: var(--accent);
      border-color: var(--accent);
    }}

    .sidebar-meta {{
      font-size: 12px;
      color: var(--text-muted);
      margin-bottom: 10px;
    }}
    .sidebar-meta span {{
      color: var(--text-primary);
      font-family: monospace;
    }}

    .radius-control {{
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}
    .radius-top-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 12px;
      color: var(--text-secondary);
    }}
    .radius-val {{
      font-weight: 700;
      color: var(--orange);
      font-size: 13px;
    }}
    #radius-slider {{
      width: 100%;
      accent-color: var(--orange);
      cursor: pointer;
    }}
    .quick-radii {{
      display: flex;
      gap: 6px;
      margin-top: 4px;
    }}
    .radius-chip {{
      padding: 2px 8px;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid var(--border);
      border-radius: 12px;
      font-size: 11px;
      cursor: pointer;
      color: var(--text-secondary);
      transition: all 0.15s;
    }}
    .radius-chip:hover, .radius-chip.active {{
      background: var(--orange-soft);
      border-color: var(--orange);
      color: var(--orange);
    }}

    .sidebar-count {{
      padding: 8px 16px;
      font-size: 12px;
      color: var(--text-secondary);
      border-bottom: 1px solid var(--border);
      background: rgba(255, 255, 255, 0.02);
      flex-shrink: 0;
    }}
    .sidebar-count strong {{
      color: var(--orange);
    }}

    .sidebar-body {{
      flex: 1;
      overflow-y: auto;
      padding: 10px;
    }}
    .sidebar-body::-webkit-scrollbar {{
      width: 6px;
    }}
    .sidebar-body::-webkit-scrollbar-thumb {{
      background: rgba(255, 255, 255, 0.15);
      border-radius: 4px;
    }}

    /* ===== NEARBY SITE CARD ===== */
    .site-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 12px;
      margin-bottom: 8px;
      cursor: pointer;
      transition: all 0.2s ease;
      position: relative;
    }}
    .site-card:hover {{
      border-color: var(--orange);
      background: var(--bg-card-hover);
      transform: translateY(-1px);
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
    }}
    .site-card-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 8px;
    }}
    .site-card-name {{
      font-size: 13.5px;
      font-weight: 600;
      color: var(--text-primary);
      line-height: 1.3;
    }}
    .site-card-dist {{
      font-size: 11px;
      font-weight: 700;
      color: var(--orange);
      background: var(--orange-soft);
      border: 1px solid rgba(255, 167, 38, 0.35);
      padding: 2px 7px;
      border-radius: 12px;
      white-space: nowrap;
      flex-shrink: 0;
    }}
    .site-card-location {{
      font-size: 11.5px;
      color: var(--text-muted);
      margin-top: 4px;
    }}

    .site-card-tags {{
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-top: 6px;
    }}
    .tag {{
      font-size: 10px;
      font-weight: 600;
      padding: 2px 6px;
      border-radius: 4px;
      white-space: nowrap;
    }}
    .tag-structure {{
      background: var(--tag-structure-bg);
      color: var(--tag-structure-text);
      border: 1px solid rgba(59, 130, 246, 0.3);
    }}
    .tag-artifact {{
      background: var(--tag-artifact-bg);
      color: var(--tag-artifact-text);
      border: 1px solid rgba(168, 85, 247, 0.3);
    }}

    .site-card-details {{
      margin-top: 8px;
      padding-top: 8px;
      border-top: 1px solid var(--border);
      display: none;
    }}
    .site-card.expanded .site-card-details {{
      display: block;
    }}
    .detail-section-title {{
      font-size: 10px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--text-muted);
      margin: 6px 0 3px 0;
    }}
    .detail-item {{
      font-size: 11.5px;
      color: var(--text-secondary);
      padding: 3px 0 3px 8px;
      border-left: 2px solid var(--border);
      margin-bottom: 2px;
    }}
    .detail-item strong {{
      color: var(--text-primary);
    }}
    .expand-hint {{
      font-size: 10px;
      color: var(--text-muted);
      margin-top: 6px;
      text-align: right;
    }}

    .sidebar-empty {{
      text-align: center;
      padding: 40px 16px;
      color: var(--text-muted);
      font-size: 13px;
    }}
    .sidebar-empty .icon {{
      font-size: 32px;
      margin-bottom: 8px;
    }}

    /* ===== CLICK HINT PILL ===== */
    .click-hint {{
      position: absolute;
      bottom: 20px;
      left: 50%;
      transform: translateX(-50%);
      z-index: 800;
      background: rgba(14, 17, 23, 0.92);
      backdrop-filter: blur(8px);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 8px 18px;
      font-size: 12.5px;
      color: var(--text-secondary);
      pointer-events: none;
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.4);
      display: flex;
      align-items: center;
      gap: 6px;
      transition: opacity 0.5s;
    }}
    .click-hint .badge {{
      background: var(--orange-soft);
      color: var(--orange);
      font-weight: 700;
      padding: 1px 6px;
      border-radius: 4px;
      font-size: 11px;
    }}

    /* ===== LEAFLET POPUP STYLES (STREAMLIT THEME) ===== */
    .leaflet-popup-content-wrapper {{
      background: var(--bg-card) !important;
      color: var(--text-primary) !important;
      border: 1px solid var(--border) !important;
      border-radius: var(--radius) !important;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5) !important;
      padding: 4px !important;
    }}
    .leaflet-popup-tip {{
      background: var(--bg-card) !important;
    }}
    .leaflet-popup-content {{
      margin: 10px 12px !important;
      line-height: 1.4 !important;
      font-family: var(--font-family) !important;
    }}
    .popup-title {{
      font-size: 14px;
      font-weight: 700;
      color: var(--text-primary);
      margin-bottom: 4px;
    }}
    .popup-meta {{
      font-size: 12px;
      color: var(--text-secondary);
      margin-bottom: 6px;
    }}
    .popup-btn {{
      margin-top: 6px;
      display: inline-block;
      width: 100%;
      text-align: center;
      padding: 5px 8px;
      background: var(--orange-soft);
      border: 1px solid rgba(255, 167, 38, 0.4);
      color: var(--orange);
      border-radius: 4px;
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
      text-decoration: none;
    }}
    .popup-btn:hover {{
      background: rgba(255, 167, 38, 0.3);
    }}
  </style>
</head>
<body>
  <header>
    <div class="header-left">
      <div class="brand">🏛️ ArchAI Map</div>
      <div class="status-badge" id="status-badge">Loading sites…</div>
    </div>
    <div class="header-actions">
      <button class="header-btn" id="layer-toggle-btn" title="Toggle between Street Map and Dark Canvas">
        🗺️ Streets
      </button>
      <button class="header-btn nearby-highlight" id="nearby-btn" title="Discover nearby sites around selected location">
        📍 Find Nearby
      </button>
      <button class="header-btn" id="toggle-all-btn" title="Toggle visibility of all database sites">
        🌐 All Sites: OFF
      </button>
      <button class="header-btn" id="reset-view-btn" title="Reset view and fit markers">
        🎯 Reset View
      </button>
    </div>
  </header>

  <div class="map-wrapper">
    <div id="map"></div>

    <!-- NEARBY SIDEBAR -->
    <div id="nearby-sidebar">
      <div class="sidebar-header">
        <div class="sidebar-title-row">
          <div class="sidebar-title">
            <span class="dot"></span>
            Nearby Archaeological Sites
          </div>
          <button class="sidebar-close" id="sidebar-close" title="Close Panel">✕</button>
        </div>
        <div class="sidebar-meta">
          Center: <span id="sidebar-coords">—</span>
        </div>
        <div class="radius-control">
          <div class="radius-top-row">
            <span>Exploration Radius</span>
            <span class="radius-val" id="radius-val">{initial_radius_km} km</span>
          </div>
          <input type="range" id="radius-slider" min="1" max="100" value="{initial_radius_km}" />
          <div class="quick-radii">
            <span class="radius-chip" data-r="5">5 km</span>
            <span class="radius-chip active" data-r="10">10 km</span>
            <span class="radius-chip" data-r="25">25 km</span>
            <span class="radius-chip" data-r="50">50 km</span>
          </div>
        </div>
      </div>
      <div class="sidebar-count" id="sidebar-count">
        Found <strong>0</strong> sites
      </div>
      <div class="sidebar-body" id="sidebar-body">
        <div class="sidebar-empty">
          <div class="icon">📍</div>
          Click anywhere on the map or click <strong>Find Nearby</strong> to explore sites.
        </div>
      </div>
    </div>

    <!-- HINT PILL -->
    <div class="click-hint" id="click-hint">
      <span class="badge">Click</span> anywhere on the map to discover nearby archaeological sites
    </div>
  </div>

  <script
    src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
    integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo="
    crossorigin=""
  ></script>
  <script>
    const ALL_SITES = {all_sites_json};
    const SEARCH_SITES = {search_sites_json};

    const map = L.map('map', {{
      center: [22.8, 72.5],
      zoom: 7,
      zoomControl: true
    }});

    // Reliable Free Map Tiles with Full Borders & Zero API Key
    const osmLayer = L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }});

    const esriDarkBase = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
      maxZoom: 16,
      attribution: 'Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ'
    }});

    const esriDarkRef = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
      maxZoom: 16
    }});

    const darkGroup = L.layerGroup([esriDarkBase, esriDarkRef]);

    // Start with OpenStreetMap for full crisp borders and state outlines
    osmLayer.addTo(map);
    let currentMapStyle = 'streets';

    const layerToggleBtn = document.getElementById('layer-toggle-btn');
    layerToggleBtn.addEventListener('click', () => {{
      if (currentMapStyle === 'streets') {{
        map.removeLayer(osmLayer);
        darkGroup.addTo(map);
        currentMapStyle = 'dark';
        layerToggleBtn.textContent = '🌙 Dark Map';
      }} else {{
        map.removeLayer(darkGroup);
        osmLayer.addTo(map);
        currentMapStyle = 'streets';
        layerToggleBtn.textContent = '🗺️ Streets';
      }}
    }});

    const sidebar = document.getElementById('nearby-sidebar');
    const sidebarClose = document.getElementById('sidebar-close');
    const sidebarCoords = document.getElementById('sidebar-coords');
    const sidebarCount = document.getElementById('sidebar-count');
    const sidebarBody = document.getElementById('sidebar-body');
    const radiusSlider = document.getElementById('radius-slider');
    const radiusVal = document.getElementById('radius-val');
    const clickHint = document.getElementById('click-hint');
    const nearbyBtn = document.getElementById('nearby-btn');
    const resetViewBtn = document.getElementById('reset-view-btn');
    const toggleAllBtn = document.getElementById('toggle-all-btn');
    const statusBadge = document.getElementById('status-badge');

    const blueIcon = L.icon({{
      iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-blue.png',
      shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png',
      iconSize: [25, 41], iconAnchor: [12, 41], popupAnchor: [1, -34], shadowSize: [41, 41]
    }});

    const orangeIcon = L.icon({{
      iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-orange.png',
      shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png',
      iconSize: [25, 41], iconAnchor: [12, 41], popupAnchor: [1, -34], shadowSize: [41, 41]
    }});

    let allSitesLayer = L.layerGroup();
    let showAllSites = false;

    let searchMarkers = [];
    let nearbyMarkers = [];
    let radiusCircle = null;
    let probeMarker = null;
    let activeLat = null;
    let activeLng = null;
    let debounceTimer = null;

    const EARTH_RADIUS_KM = 6371.0;
    function haversineDistance(lat1, lon1, lat2, lon2) {{
      const toRad = x => (x * Math.PI) / 180;
      const dLat = toRad(lat2 - lat1);
      const dLon = toRad(lon2 - lon1);
      const a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
                Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
                Math.sin(dLon / 2) * Math.sin(dLon / 2);
      return EARTH_RADIUS_KM * 2 * Math.asin(Math.sqrt(a));
    }}

    function initSearchResults() {{
      searchMarkers.forEach(m => map.removeLayer(m));
      searchMarkers = [];

      if (!SEARCH_SITES || SEARCH_SITES.length === 0) {{
        statusBadge.textContent = `${{ALL_SITES.length}} sites in database`;
        return;
      }}

      statusBadge.textContent = `${{SEARCH_SITES.length}} search result${{SEARCH_SITES.length !== 1 ? 's' : ''}}`;

      const bounds = [];
      const grouped = {{}};

      SEARCH_SITES.forEach(s => {{
        if (s.latitude == null || s.longitude == null) return;
        const key = `${{s.latitude}},${{s.longitude}}`;
        if (!grouped[key]) grouped[key] = [];
        grouped[key].push(s);
      }});

      Object.values(grouped).forEach(group => {{
        const first = group[0];
        let popup = `<div class="popup-title">${{group.length > 1 ? group.length + ' Results at Location' : (first.structure_name || first.site_name)}}</div>`;
        popup += `<div class="popup-meta"><strong>Site:</strong> ${{first.site_name || 'N/A'}}<br><strong>Location:</strong> ${{first.district || ''}}${{first.district && first.state ? ', ' : ''}}${{first.state || ''}}</div>`;

        if (first.structure_name || first.structure_type) {{
          popup += `<div style="font-size:11.5px;color:#93C5FD;margin-bottom:4px;">🏛️ ${{first.structure_name}} (${{first.structure_type || 'Structure'}})</div>`;
        }}
        if (first.artifact_name || first.artifact_type) {{
          popup += `<div style="font-size:11.5px;color:#D8B4FE;margin-bottom:4px;">🏺 ${{first.artifact_name}} (${{first.artifact_type || 'Artifact'}})</div>`;
        }}

        popup += `<button class="popup-btn" onclick="window.exploreNearbyAt(${{first.latitude}}, ${{first.longitude}})">📍 Find Nearby Archaeological Sites</button>`;

        const marker = L.marker([first.latitude, first.longitude], {{ icon: blueIcon }}).addTo(map);
        marker.bindPopup(popup);
        searchMarkers.push(marker);
        bounds.push([first.latitude, first.longitude]);
      }});

      if (bounds.length > 0) {{
        map.fitBounds(bounds, {{ padding: [40, 40], maxZoom: 14 }});
      }}
    }}

    function initAllSitesLayer() {{
      ALL_SITES.forEach(site => {{
        if (site.latitude == null || site.longitude == null) return;
        const cm = L.circleMarker([site.latitude, site.longitude], {{
          radius: 4,
          color: 'rgba(255, 167, 38, 0.6)',
          fillColor: 'rgba(255, 167, 38, 0.35)',
          fillOpacity: 0.7,
          weight: 1.5
        }});

        let popup = `<div class="popup-title">${{site.name}}</div>`;
        popup += `<div class="popup-meta">${{site.district || ''}}${{site.district && site.state ? ', ' : ''}}${{site.state || ''}}</div>`;
        popup += `<button class="popup-btn" onclick="window.exploreNearbyAt(${{site.latitude}}, ${{site.longitude}})">📍 Find Nearby Archaeological Sites</button>`;
        cm.bindPopup(popup);

        allSitesLayer.addLayer(cm);
      }});
    }}

    toggleAllBtn.addEventListener('click', () => {{
      showAllSites = !showAllSites;
      if (showAllSites) {{
        map.addLayer(allSitesLayer);
        toggleAllBtn.textContent = '🌐 All Sites: ON';
        toggleAllBtn.classList.add('primary');
      }} else {{
        map.removeLayer(allSitesLayer);
        toggleAllBtn.textContent = '🌐 All Sites: OFF';
        toggleAllBtn.classList.remove('primary');
      }}
    }});

    function clearNearby() {{
      nearbyMarkers.forEach(m => map.removeLayer(m));
      nearbyMarkers = [];
      if (radiusCircle) {{ map.removeLayer(radiusCircle); radiusCircle = null; }}
      if (probeMarker) {{ map.removeLayer(probeMarker); probeMarker = null; }}
    }}

    window.exploreNearbyAt = function(lat, lng) {{
      triggerNearby(lat, lng);
    }};

    function triggerNearby(lat, lng) {{
      activeLat = lat;
      activeLng = lng;
      sidebar.classList.add('open');
      sidebarCoords.textContent = `${{lat.toFixed(4)}}, ${{lng.toFixed(4)}}`;
      executeNearbySearch();
    }}

    function executeNearbySearch() {{
      if (activeLat === null || activeLng === null) return;

      const radius = parseFloat(radiusSlider.value);
      radiusVal.textContent = `${{radius}} km`;

      clearNearby();

      probeMarker = L.circleMarker([activeLat, activeLng], {{
        radius: 7,
        color: '#FF4B4B',
        fillColor: '#FF4B4B',
        fillOpacity: 0.9,
        weight: 2
      }}).addTo(map);

      radiusCircle = L.circle([activeLat, activeLng], {{
        radius: radius * 1000,
        color: 'rgba(255, 167, 38, 0.85)',
        fillColor: 'rgba(255, 167, 38, 0.12)',
        weight: 2,
        dashArray: '6 4'
      }}).addTo(map);

      const nearbySites = [];
      ALL_SITES.forEach(s => {{
        if (s.latitude == null || s.longitude == null) return;
        const d = haversineDistance(activeLat, activeLng, s.latitude, s.longitude);
        if (d <= radius) {{
          const item = Object.assign({{}}, s);
          item.distance_km = Math.round(d * 100) / 100;
          nearbySites.push(item);
        }}
      }});

      nearbySites.sort((a, b) => a.distance_km - b.distance_km);

      renderNearbySidebar(nearbySites, radius);
      renderNearbyMarkers(nearbySites);
    }}

    function renderNearbySidebar(sites, radius) {{
      sidebarCount.innerHTML = `Found <strong>${{sites.length}}</strong> site${{sites.length !== 1 ? 's' : ''}} within <strong>${{radius}} km</strong>`;

      if (sites.length === 0) {{
        sidebarBody.innerHTML = `
          <div class="sidebar-empty">
            <div class="icon">🏜️</div>
            No archaeological sites found within ${{radius}} km.<br>
            <span style="font-size: 11.5px; margin-top: 6px; display: inline-block;">Try dragging the slider to increase the radius.</span>
          </div>`;
        return;
      }}

      let html = '';
      sites.forEach((site, idx) => {{
        const hasStructs = site.structures && site.structures.length > 0;
        const hasArts = site.artifacts && site.artifacts.length > 0;
        const hasDetails = hasStructs || hasArts;

        let tagsHtml = '';
        if (hasStructs) {{
          site.structures.slice(0, 3).forEach(st => {{
            tagsHtml += `<span class="tag tag-structure">${{st.type || st.name}}</span>`;
          }});
          if (site.structures.length > 3) {{
            tagsHtml += `<span class="tag tag-structure">+${{site.structures.length - 3}} more</span>`;
          }}
        }}
        if (hasArts) {{
          site.artifacts.slice(0, 3).forEach(ar => {{
            tagsHtml += `<span class="tag tag-artifact">${{ar.type || ar.name}}</span>`;
          }});
          if (site.artifacts.length > 3) {{
            tagsHtml += `<span class="tag tag-artifact">+${{site.artifacts.length - 3}} more</span>`;
          }}
        }}

        let detailsHtml = '';
        if (hasDetails) {{
          detailsHtml = '<div class="site-card-details">';
          if (hasStructs) {{
            detailsHtml += '<div class="detail-section-title">🏛️ Structures</div>';
            site.structures.forEach(st => {{
              detailsHtml += `<div class="detail-item"><strong>${{st.name}}</strong>${{st.type ? ' (' + st.type + ')' : ''}}${{st.description ? '<br><span style="color:var(--text-muted)">' + st.description + '</span>' : ''}}</div>`;
            }});
          }}
          if (hasArts) {{
            detailsHtml += '<div class="detail-section-title">🏺 Artifacts</div>';
            site.artifacts.forEach(ar => {{
              detailsHtml += `<div class="detail-item"><strong>${{ar.name}}</strong>${{ar.type ? ' (' + ar.type + ')' : ''}}${{ar.description ? '<br><span style="color:var(--text-muted)">' + ar.description + '</span>' : ''}}</div>`;
            }});
          }}
          detailsHtml += '</div>';
        }}

        html += `
          <div class="site-card" data-lat="${{site.latitude}}" data-lng="${{site.longitude}}" data-idx="${{idx}}">
            <div class="site-card-header">
              <div class="site-card-name">${{site.name}}</div>
              <div class="site-card-dist">${{site.distance_km}} km</div>
            </div>
            <div class="site-card-location">
              ${{site.district || ''}}${{site.district && site.state ? ', ' : ''}}${{site.state || ''}}
              ${{site.address ? ' &middot; ' + site.address : ''}}
            </div>
            ${{tagsHtml ? '<div class="site-card-tags">' + tagsHtml + '</div>' : ''}}
            ${{detailsHtml}}
            ${{hasDetails ? '<div class="expand-hint">click to expand details & pan map</div>' : ''}}
          </div>`;
      }});

      sidebarBody.innerHTML = html;

      sidebarBody.querySelectorAll('.site-card').forEach(card => {{
        card.addEventListener('click', () => {{
          const lat = parseFloat(card.dataset.lat);
          const lng = parseFloat(card.dataset.lng);
          map.flyTo([lat, lng], 14, {{ duration: 0.8 }});

          nearbyMarkers.forEach(m => {{
            if (m.getLatLng && Math.abs(m.getLatLng().lat - lat) < 0.0001 && Math.abs(m.getLatLng().lng - lng) < 0.0001) {{
              m.openPopup();
            }}
          }});

          card.classList.toggle('expanded');
          const hint = card.querySelector('.expand-hint');
          if (hint) {{
            hint.textContent = card.classList.contains('expanded') ? 'click to collapse' : 'click to expand details & pan map';
          }}
        }});
      }});
    }}

    function renderNearbyMarkers(sites) {{
      sites.forEach(site => {{
        if (site.latitude == null || site.longitude == null) return;

        let popup = `<div class="popup-title">${{site.name}}</div>`;
        popup += `<div class="popup-meta">${{site.district || ''}}${{site.district && site.state ? ', ' : ''}}${{site.state || ''}}<br><strong style="color:#FFA726;">${{site.distance_km}} km away</strong></div>`;

        if (site.structures && site.structures.length > 0) {{
          popup += `<div style="font-size:11px;color:#93C5FD;margin-bottom:3px;">🏛️ Structures: ${{site.structures.map(s => s.name).join(', ')}}</div>`;
        }}
        if (site.artifacts && site.artifacts.length > 0) {{
          popup += `<div style="font-size:11px;color:#D8B4FE;margin-bottom:3px;">🏺 Artifacts: ${{site.artifacts.map(a => a.name).join(', ')}}</div>`;
        }}

        const marker = L.marker([site.latitude, site.longitude], {{ icon: orangeIcon }}).addTo(map);
        marker.bindPopup(popup);
        nearbyMarkers.push(marker);
      }});
    }}

    map.on('click', e => {{
      hideHint();
      triggerNearby(e.latlng.lat, e.latlng.lng);
    }});

    nearbyBtn.addEventListener('click', () => {{
      if (searchMarkers.length > 0) {{
        let sumLat = 0, sumLng = 0;
        searchMarkers.forEach(m => {{
          const ll = m.getLatLng();
          sumLat += ll.lat;
          sumLng += ll.lng;
        }});
        triggerNearby(sumLat / searchMarkers.length, sumLng / searchMarkers.length);
      }} else if (activeLat !== null && activeLng !== null) {{
        triggerNearby(activeLat, activeLng);
      }} else {{
        triggerNearby(23.025, 72.597);
      }}
    }});

    resetViewBtn.addEventListener('click', () => {{
      if (searchMarkers.length > 0) {{
        const b = searchMarkers.map(m => m.getLatLng());
        map.fitBounds(b, {{ padding: [40, 40], maxZoom: 14 }});
      }} else {{
        map.setView([22.8, 72.5], 7);
      }}
    }});

    sidebarClose.addEventListener('click', () => {{
      sidebar.classList.remove('open');
      clearNearby();
    }});

    radiusSlider.addEventListener('input', () => {{
      radiusVal.textContent = `${{radiusSlider.value}} km`;
      document.querySelectorAll('.radius-chip').forEach(c => {{
        c.classList.toggle('active', c.dataset.r === radiusSlider.value);
      }});
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(executeNearbySearch, 250);
    }});

    document.querySelectorAll('.radius-chip').forEach(chip => {{
      chip.addEventListener('click', () => {{
        document.querySelectorAll('.radius-chip').forEach(c => c.classList.remove('active'));
        chip.classList.add('active');
        radiusSlider.value = chip.dataset.r;
        radiusVal.textContent = `${{chip.dataset.r}} km`;
        executeNearbySearch();
      }});
    }});

    function hideHint() {{
      if (clickHint) {{
        clickHint.style.opacity = '0';
        setTimeout(() => {{ clickHint.style.display = 'none'; }}, 500);
      }}
    }}
    setTimeout(hideHint, 8000);

    initAllSitesLayer();
    initSearchResults();
  </script>
</body>
</html>
"""
    return html_content


def render_archai_map(search_results=None, height=680, initial_radius_km=10):
    """
    Renders the Archai Map & Nearby feature component in Streamlit.
    """
    html_code = build_archai_map_html(search_results, initial_radius_km)
    components.html(html_code, height=height, scrolling=False)
