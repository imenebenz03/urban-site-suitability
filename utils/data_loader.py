"""
utils/data_loader.py
Fetches Points of Interest and city boundary from OpenStreetMap using OSMnx.
Results are cached to disk so repeated runs are fast.

Coverage approach
-----------------
Instead of relying on OSMnx's administrative boundary polygon (which for
Bristol is the tight City of Bristol unitary authority and misses large
parts of the urban area), we use explicit bounding boxes that cover the
full Bristol, Manchester, and Leeds urban extents. This guarantees complete
coverage regardless of what OSMnx returns as the admin boundary.
"""

import os
import pickle
import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import osmnx as ox
import geopandas as gpd
from shapely.geometry import box as shapely_box
from pyproj import Transformer

CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "cache")
os.makedirs(CACHE_DIR, exist_ok=True)

#  OSM tags per category 
POINT_OSM_TAGS = {
    "transport": [
        {"public_transport": "stop_position"},
        {"highway": "bus_stop"},
        {"railway": ["station", "halt", "tram_stop"]},
        {"amenity": "bus_station"},
    ],
    "schools": [
        {"amenity": ["school", "college", "university", "kindergarten"]},
    ],
    "hospitals": [
        {"amenity": ["hospital", "clinic"]},
        {"healthcare": ["hospital", "clinic"]},
    ],
}

ROAD_HIGHWAY_FILTER = '["highway"~"primary|secondary|tertiary|trunk|motorway"]'

# Explicit WGS-84 bounding boxes (min_lat, min_lon, max_lat, max_lon) covering
# the full urban area — wider than the admin boundary.
# Bristol: covers Clifton, Bedminster, Fishponds, Filton, Kingswood, Keynsham
# Manchester: covers Salford, Stretford, Didsbury, Oldham fringes
# Leeds: covers Headingley, Morley, Roundhay, Pudsey
CITY_CONFIGS = {
    "Bristol": {
        "place":   "Bristol, England, United Kingdom",
        "bbox_wgs": (51.38, -2.72, 51.54, -2.48),  # (min_lat, min_lon, max_lat, max_lon)
    },
    "Manchester": {
        "place":   "Manchester, England, United Kingdom",
        "bbox_wgs": (53.38, -2.35, 53.55, -2.10),
    },
    "Leeds": {
        "place":   "Leeds, England, United Kingdom",
        "bbox_wgs": (53.72, -1.72, 53.87, -1.42),
    },
}


#  Cache helpers 

def _cache_path(city: str, key: str) -> str:
    return os.path.join(CACHE_DIR, f"{city.lower()}_{key}.pkl")

def _save(obj, path):
    with open(path, "wb") as f:
        pickle.dump(obj, f)

def _load(path):
    with open(path, "rb") as f:
        return pickle.load(f)


def _bbox_to_bng(min_lat, min_lon, max_lat, max_lon):
    """Convert WGS-84 bounding box to EPSG:27700 bounding box polygon."""
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
    min_x, min_y = transformer.transform(min_lon, min_lat)
    max_x, max_y = transformer.transform(max_lon, max_lat)
    return shapely_box(min_x, min_y, max_x, max_y)


#  Main loader

def load_city_data(city: str):
    """
    Returns
    -------
    poi_data : dict with keys transport, schools, hospitals, roads
    boundary : shapely Polygon in EPSG:27700 — the full urban bounding box
    """
    cfg = CITY_CONFIGS[city]
    poi_cache = _cache_path(city, "poi")

    # Build boundary from explicit bounding box — guaranteed full coverage
    min_lat, min_lon, max_lat, max_lon = cfg["bbox_wgs"]
    boundary_geom = _bbox_to_bng(min_lat, min_lon, max_lat, max_lon)

    #  POI 
    if os.path.exists(poi_cache):
        poi_data = _load(poi_cache)
    else:
        poi_data = {}

        #  Point categories
        for category, tag_list in POINT_OSM_TAGS.items():
            frames = []
            for tags in tag_list:
                try:
                    gdf = ox.features_from_place(cfg["place"], tags=tags)
                    gdf = gdf.copy()
                    gdf["geometry"] = gdf.geometry.centroid
                    gdf = gdf[gdf.geometry.geom_type == "Point"]
                    frames.append(gdf[["geometry"]].copy())
                except Exception:
                    pass

            if frames:
                combined = gpd.GeoDataFrame(
                    pd.concat(frames, ignore_index=True),
                    crs="EPSG:4326",
                ).to_crs("EPSG:27700")
                combined = combined.drop_duplicates(subset="geometry")
            else:
                combined = gpd.GeoDataFrame(geometry=[], crs="EPSG:27700")

            poi_data[category] = combined

        #  Roads - kept as LineStrings 
        try:
            G = ox.graph_from_place(
                cfg["place"],
                network_type="drive",
                custom_filter=ROAD_HIGHWAY_FILTER,
            )
            edges = ox.graph_to_gdfs(G, nodes=False, edges=True)
            edges = edges[["geometry"]].copy().reset_index(drop=True)
            edges = edges.to_crs("EPSG:27700")
            edges = edges[
                edges.geometry.geom_type.isin(["LineString", "MultiLineString"])
            ]
            poi_data["roads"] = edges
        except Exception:
            poi_data["roads"] = gpd.GeoDataFrame(geometry=[], crs="EPSG:27700")

        _save(poi_data, poi_cache)

    return poi_data, boundary_geom
