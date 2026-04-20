"""
utils/scorer.py
Computes accessibility distances, normalises them, and applies the
weighted suitability formula described in the project specification.

Formula:
    Suitability = (w_t * T) + (w_s * S) + (w_h * H) + (w_r * R)   × 100

Where T, S, H, R are scores in [0, 1] — higher = better access.
Distance is converted to score by inversion: score = 1 - (d / max_d)

Distance method:
    - Transport / schools / hospitals: cKDTree nearest-neighbour to point coords.
    - Roads: Shapely nearest_points() on the actual LineString geometry, giving
      the true perpendicular distance to the road, not to a centroid.

All distances are in metres (British National Grid, EPSG:27700).
"""

import numpy as np
import geopandas as gpd
from scipy.spatial import cKDTree
from shapely.ops import nearest_points


# Maximum distances used for normalisation (in metres).
# Points beyond these thresholds receive a score of 0 for that criterion.
MAX_DISTANCES = {
    "transport": 1500,   # 1.5 km — typical walkable transit catchment
    "schools":   1200,   # 1.2 km
    "hospitals": 3000,   # 3.0 km — hospitals are sparser
    "roads":      600,   # 0.6 km — access to major road network
}


#  Point-based nearest-neighbour (transport / schools / hospitals)

def _build_kdtree(poi_gdf: gpd.GeoDataFrame):
    """Return a cKDTree for fast nearest-neighbour lookup on point GDFs."""
    if poi_gdf is None or len(poi_gdf) == 0:
        return None
    coords = np.column_stack([poi_gdf.geometry.x, poi_gdf.geometry.y])
    return cKDTree(coords)


def _point_distances(query_coords: np.ndarray, poi_gdf: gpd.GeoDataFrame, max_d: float) -> np.ndarray:
    """Return array of distances (m) to nearest point POI for each query coord."""
    tree = _build_kdtree(poi_gdf)
    if tree is None:
        return np.full(len(query_coords), max_d)
    dists, _ = tree.query(query_coords, k=1)
    return dists


#  Line-based nearest distance (roads)

def _road_distances(query_gdf: gpd.GeoDataFrame, road_gdf: gpd.GeoDataFrame, max_d: float) -> np.ndarray:
    """
    For each candidate point compute the true nearest distance to any road line.

    Uses Shapely's nearest_points() on the unioned road geometry to find the
    closest point ON the road line — NOT the centroid of a road segment.
    This gives an accurate measure of how close a location is to the road network.

    Falls back to max_d if no road data is available.
    """
    if road_gdf is None or len(road_gdf) == 0:
        return np.full(len(query_gdf), max_d)

    # Union all road lines into one geometry for efficient nearest-point lookup
    road_union = road_gdf.geometry.union_all()

    dists = np.empty(len(query_gdf))
    for i, pt in enumerate(query_gdf.geometry):
        nearest_pt_on_road, _ = nearest_points(road_union, pt)
        dists[i] = pt.distance(nearest_pt_on_road)

    return dists


# Public API 

def compute_distances(grid_gdf: gpd.GeoDataFrame, poi_data: dict) -> gpd.GeoDataFrame:
    """
    For each candidate point compute the distance (metres, EPSG:27700) to
    the nearest feature in each category.

    - transport / schools / hospitals: nearest-neighbour to point centroids
      via cKDTree (fast).
    - roads: nearest distance to the road LINE geometry via Shapely
      nearest_points() — not to a centroid.

    Adds columns: dist_transport_m, dist_schools_m, dist_hospitals_m, dist_roads_m
    """
    gdf = grid_gdf.copy()
    query_coords = np.column_stack([gdf.geometry.x, gdf.geometry.y])

    for category in ["transport", "schools", "hospitals"]:
        col = f"dist_{category}_m"
        gdf[col] = _point_distances(
            query_coords,
            poi_data.get(category),
            MAX_DISTANCES[category],
        )

    # Roads use line-distance, not point-distance
    gdf["dist_roads_m"] = _road_distances(
        gdf,
        poi_data.get("roads"),
        MAX_DISTANCES["roads"],
    )

    return gdf


def normalize_scores(grid_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Convert raw distances to [0, 1] scores where 1 = best access (closest).

    score = max(0,  1 - distance / max_distance)

    Adds columns: score_transport, score_schools, score_hospitals, score_roads
    """
    gdf = grid_gdf.copy()

    for category in ["transport", "schools", "hospitals", "roads"]:
        dist_col  = f"dist_{category}_m"
        score_col = f"score_{category}"
        max_d = MAX_DISTANCES[category]
        gdf[score_col] = (1.0 - gdf[dist_col] / max_d).clip(lower=0.0, upper=1.0)

    return gdf


def compute_suitability(grid_gdf: gpd.GeoDataFrame, weights: dict) -> gpd.GeoDataFrame:
    """
    Apply the weighted suitability formula and classify each candidate point.

    Suitability = (w_t·T + w_s·S + w_h·H + w_r·R) × 100

    Note on roads: road proximity is used here as a simple accessibility
    indicator — closer to a major road = higher road score.  In a more
    advanced version this could be modelled as an optimal distance band
    (e.g. 100–400 m) to balance accessibility against noise and pollution.

    Parameters
    ----------
    weights : dict with keys transport, schools, hospitals, roads.
              Auto-normalised to sum to 1.0 if they do not already.

    Adds columns: suitability (0–100 float), category (High / Medium / Low)
    """
    gdf = grid_gdf.copy()

    w = weights
    total = sum(w.values()) or 1.0

    gdf["suitability"] = (
        (w["transport"] / total) * gdf["score_transport"] +
        (w["schools"]   / total) * gdf["score_schools"]   +
        (w["hospitals"] / total) * gdf["score_hospitals"] +
        (w["roads"]     / total) * gdf["score_roads"]
    ) * 100

    gdf["suitability"] = gdf["suitability"].round(1)
    gdf["category"]    = gdf["suitability"].apply(_categorise)

    return gdf


def _categorise(score: float) -> str:
    if score >= 70:
        return "High"
    if score >= 40:
        return "Medium"
    return "Low"
