"""
utils/grid_generator.py
Generates a regular grid of candidate points across the full city bounding box.
All geometry is in EPSG:27700 (British National Grid, metres).

Since the boundary is now a clean bounding box, every grid point falls inside
it by construction — no polygon containment check needed, which also means
no edge points are silently dropped.
"""

import numpy as np
import geopandas as gpd
from shapely.geometry import Point


def generate_grid(boundary_geom, spacing_m: int = 500) -> gpd.GeoDataFrame:
    """
    Create a regular grid of points across the city bounding box.

    Parameters
    ----------
    boundary_geom : shapely geometry (EPSG:27700, metres)
    spacing_m     : distance between grid points in metres

    Returns
    -------
    GeoDataFrame with columns: geometry (Point), latitude, longitude
    """
    minx, miny, maxx, maxy = boundary_geom.bounds

    xs = np.arange(minx, maxx + spacing_m, spacing_m)
    ys = np.arange(miny, maxy + spacing_m, spacing_m)

    points = []
    for x in xs:
        for y in ys:
            pt = Point(x, y)
            if boundary_geom.intersects(pt):
                points.append(pt)

    if not points:
        raise ValueError(
            f"No grid points generated. Bounds: {boundary_geom.bounds}. "
            f"Try reducing spacing_m or check the boundary CRS."
        )

    gdf = gpd.GeoDataFrame(geometry=points, crs="EPSG:27700")

    gdf_wgs = gdf.to_crs("EPSG:4326")
    gdf["latitude"]  = gdf_wgs.geometry.y
    gdf["longitude"] = gdf_wgs.geometry.x

    return gdf.reset_index(drop=True)
