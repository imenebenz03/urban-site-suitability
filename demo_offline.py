"""
demo_offline.py
────────────────
Runs the scoring engine with MOCK data (no internet required).
Use this to verify the logic works before running the full Streamlit app.

Run:
    python demo_offline.py
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point
from scipy.spatial import cKDTree

print("=" * 60)
print("Urban Suitability Recommender — Offline Demo")
print("City: Bristol (mock data)")
print("=" * 60)

#  1. Mock POI data (approximate Bristol locations) 

def make_poi(coords):
    """coords: list of (lat, lon) in WGS-84; returns GDF in BNG."""
    pts = [Point(lon, lat) for lat, lon in coords]
    return gpd.GeoDataFrame(geometry=pts, crs="EPSG:4326").to_crs("EPSG:27700")

mock_poi = {
    "transport": make_poi([
        (51.4492, -2.5879), (51.4653, -2.5907), (51.4812, -2.6012),
        (51.4421, -2.6102), (51.4601, -2.5501), (51.4731, -2.5331),
        (51.4551, -2.6231), (51.4901, -2.5701), (51.4451, -2.5551),
    ]),
    "schools": make_poi([
        (51.4671, -2.5711), (51.4521, -2.6001), (51.4801, -2.5981),
        (51.4431, -2.5401), (51.4611, -2.5301), (51.4901, -2.5501),
        (51.4531, -2.6201), (51.4741, -2.6101), (51.4441, -2.5881),
    ]),
    "hospitals": make_poi([
        (51.4631, -2.5961), (51.4551, -2.6081), (51.4471, -2.5781),
        (51.4811, -2.5611), (51.4401, -2.6001), (51.4701, -2.5451),
    ]),
    "roads": make_poi([
        (51.4550, -2.5950), (51.4600, -2.6100), (51.4750, -2.5800),
        (51.4450, -2.5700), (51.4700, -2.5400), (51.4500, -2.6300),
        (51.4850, -2.5500), (51.4400, -2.6200), (51.4650, -2.5600),
    ]),
}

print(f"\nPOI counts:")
for k, v in mock_poi.items():
    print(f"  {k:12s}: {len(v)} points")

#2. Mini candidate grid 
from shapely.geometry import box as shapely_box

# Bristol bounding box (approx)
bristol_bbox_wgs = shapely_box(-2.67, 51.40, -2.52, 51.51)
bbox_gdf = gpd.GeoDataFrame(geometry=[bristol_bbox_wgs], crs="EPSG:4326").to_crs("EPSG:27700")
boundary = bbox_gdf.geometry[0]

spacing_m = 600
minx, miny, maxx, maxy = boundary.bounds
xs = np.arange(minx, maxx, spacing_m)
ys = np.arange(miny, maxy, spacing_m)

pts, lats, lons = [], [], []
for x in xs:
    for y in ys:
        pt = Point(x, y)
        if boundary.contains(pt):
            pts.append(pt)
            wgs = gpd.GeoDataFrame(geometry=[pt], crs="EPSG:27700").to_crs("EPSG:4326")
            lats.append(round(wgs.geometry[0].y, 5))
            lons.append(round(wgs.geometry[0].x, 5))

grid = gpd.GeoDataFrame({"latitude": lats, "longitude": lons, "geometry": pts}, crs="EPSG:27700")
print(f"\nGrid: {len(grid)} candidate points at {spacing_m} m spacing")

# 3. Distances 

MAX_DIST = {"transport": 1500, "schools": 1200, "hospitals": 3000, "roads": 600}
query = np.column_stack([grid.geometry.x, grid.geometry.y])

for cat in ["transport", "schools", "hospitals", "roads"]:
    poi = mock_poi[cat]
    tree = cKDTree(np.column_stack([poi.geometry.x, poi.geometry.y]))
    dists, _ = tree.query(query, k=1)
    grid[f"dist_{cat}_m"] = dists.round(1)
    grid[f"score_{cat}"] = (1 - dists / MAX_DIST[cat]).clip(0, 1).round(4)

#  4. Weighted scoring

weights = {"transport": 0.40, "schools": 0.30, "hospitals": 0.20, "roads": 0.10}

grid["suitability"] = (
    weights["transport"] * grid["score_transport"] +
    weights["schools"]   * grid["score_schools"]   +
    weights["hospitals"] * grid["score_hospitals"] +
    weights["roads"]     * grid["score_roads"]
) * 100
grid["suitability"] = grid["suitability"].round(1)
grid["category"] = grid["suitability"].apply(
    lambda s: "High" if s >= 70 else ("Medium" if s >= 40 else "Low")
)

# 5. Results

print(f"\nWeights used:")
for k, v in weights.items():
    print(f"  {k:12s}: {v:.2f}")

print(f"\nSummary statistics:")
print(f"  Mean score  : {grid['suitability'].mean():.1f}")
print(f"  Max score   : {grid['suitability'].max():.1f}")
print(f"  Min score   : {grid['suitability'].min():.1f}")
print(f"  High (≥70)  : {(grid['category']=='High').sum()} points")
print(f"  Medium      : {(grid['category']=='Medium').sum()} points")
print(f"  Low (<40)   : {(grid['category']=='Low').sum()} points")

print(f"\nTop 10 most suitable locations:")
top10 = grid.nlargest(10, "suitability")
display = top10[["latitude", "longitude", "suitability", "category",
                  "dist_transport_m", "dist_schools_m",
                  "dist_hospitals_m", "dist_roads_m"]].copy()
display.index = range(1, 11)
print(display.to_string())

print(f"\nBottom 5 (least suitable):")
bottom5 = grid.nsmallest(5, "suitability")
bottom5.index = range(1, 6)
print(bottom5[["latitude", "longitude", "suitability", "category"]].to_string())

# 6. Save CSV 

out_path = "outputs/demo_results.csv"
import os; os.makedirs("outputs", exist_ok=True)
grid.drop(columns="geometry").to_csv(out_path, index=False)
print(f"\nFull results saved to: {out_path}")
print("\nDemo complete. Run `streamlit run app.py` for the full interactive app.")
