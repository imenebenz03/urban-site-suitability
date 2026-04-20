"""
utils/visualizer.py
Builds all visual outputs:
  - Folium interactive map  (colour-coded candidate points + POI markers)
  - Plotly score histogram
  - Pandas ranking table
"""

import folium
from folium.plugins import MarkerCluster
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import geopandas as gpd
import numpy as np


#  Colour helpers

def _score_to_colour(score: float) -> str:
    """Return a hex colour on a Red → Yellow → Green gradient."""
    score = max(0, min(100, score))
    if score >= 70:
        # Green family
        g = int(120 + (score - 70) / 30 * 80)
        return f"#{20:02x}{g:02x}{30:02x}"
    elif score >= 40:
        # Amber/yellow family
        r = int(200 + (score - 40) / 30 * 55)
        g = int(140 + (score - 40) / 30 * 60)
        return f"#{r:02x}{g:02x}{30:02x}"
    else:
        # Red family
        r = int(180 + score / 40 * 50)
        return f"#{r:02x}{40:02x}{40:02x}"


POI_STYLES = {
    "transport": {"color": "blue",   "icon": "bus",     "prefix": "fa"},
    "schools":   {"color": "purple", "icon": "graduation-cap", "prefix": "fa"},
    "hospitals": {"color": "red",    "icon": "plus-square",    "prefix": "fa"},
    "roads":     {"color": "gray",   "icon": "road",           "prefix": "fa"},
}


# Folium map 

def build_folium_map(
    grid_gdf: gpd.GeoDataFrame,
    poi_data: dict,
    show_poi: bool = True,
    top_n: int = 20,
) -> folium.Map:
    """
    Builds a Folium map with:
      - Circle markers for every candidate point (colour = suitability)
      - Star markers for the top-N highest scoring points
      - Clustered POI markers (optional)
      - A legend
    """
    # Centre map on the grid centroid
    centre_lat = grid_gdf["latitude"].mean()
    centre_lng = grid_gdf["longitude"].mean()

    fmap = folium.Map(
        location=[centre_lat, centre_lng],
        zoom_start=12,
        tiles="CartoDB positron",
    )

    # Candidate point layer 
    candidate_group = folium.FeatureGroup(name="Candidate locations", show=True)

    for _, row in grid_gdf.iterrows():
        colour = _score_to_colour(row["suitability"])
        popup_html = f"""
        <div style="font-family:sans-serif;font-size:13px;min-width:160px">
          <b>Suitability: {row['suitability']:.1f}/100</b>
          <span style="color:{colour}">&#9679;</span><br>
          <span style="font-size:11px;color:#666">{row['category']} suitability</span><hr style="margin:4px 0">
          Transport score: {row['score_transport']:.2f}<br>
          School score:    {row['score_schools']:.2f}<br>
          Hospital score:  {row['score_hospitals']:.2f}<br>
          Road score:      {row['score_roads']:.2f}<hr style="margin:4px 0">
          Nearest transport: {row['dist_transport_m']:.0f} m<br>
          Nearest school:    {row['dist_schools_m']:.0f} m<br>
          Nearest hospital:  {row['dist_hospitals_m']:.0f} m<br>
          Nearest road:      {row['dist_roads_m']:.0f} m<hr style="margin:4px 0">
          <small style="color:#999">{row['latitude']:.4f}, {row['longitude']:.4f}</small>
        </div>
        """
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=7,
            color=colour,
            fill=True,
            fill_color=colour,
            fill_opacity=0.75,
            weight=0.5,
            popup=folium.Popup(popup_html, max_width=220),
            tooltip=f"Score: {row['suitability']:.0f} — {row['category']}",
        ).add_to(candidate_group)

    candidate_group.add_to(fmap)

    # Top-N star markers 
    top_group = folium.FeatureGroup(name=f"Top {top_n} locations", show=True)
    top_rows  = grid_gdf.nlargest(top_n, "suitability")

    for rank, (_, row) in enumerate(top_rows.iterrows(), start=1):
        folium.Marker(
            location=[row["latitude"], row["longitude"]],
            icon=folium.DivIcon(
                html=f"""<div style="
                    background:#1a6e22;color:white;border-radius:50%;
                    width:22px;height:22px;display:flex;align-items:center;
                    justify-content:center;font-size:10px;font-weight:bold;
                    border:2px solid white;box-shadow:0 1px 3px rgba(0,0,0,.4)">
                    {rank}</div>""",
                icon_size=(22, 22),
                icon_anchor=(11, 11),
            ),
            tooltip=f"#{rank} Score: {row['suitability']:.1f}",
        ).add_to(top_group)

    top_group.add_to(fmap)

    # POI markers 
    if show_poi:
        for category, style in POI_STYLES.items():
            poi_gdf = poi_data.get(category)
            if poi_gdf is None or len(poi_gdf) == 0:
                continue
            poi_wgs = poi_gdf.to_crs("EPSG:4326").copy()
            # Roads are LineStrings — use centroid for map marker placement only.
            # This does not affect distance calculations (scorer.py uses the full line).
            poi_wgs["geometry"] = poi_wgs.geometry.centroid
            cluster = MarkerCluster(name=f"POI — {category.title()}", show=False)
            for _, pt in poi_wgs.iterrows():
                folium.Marker(
                    location=[pt.geometry.y, pt.geometry.x],
                    icon=folium.Icon(
                        color=style["color"],
                        icon=style["icon"],
                        prefix=style["prefix"],
                    ),
                    tooltip=category.title(),
                ).add_to(cluster)
            cluster.add_to(fmap)

    #  Legend 
    legend_html = """
    <div style="
        position: fixed; bottom: 40px; right: 15px; z-index: 1000;
        background: white; padding: 12px 16px; border-radius: 8px;
        border: 1px solid #ccc; font-family: sans-serif; font-size: 13px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.2);">
      <b style="font-size:14px">Suitability</b><br>
      <span style="color:#147a1e">&#9679;</span> High (&ge;70)<br>
      <span style="color:#c87a10">&#9679;</span> Medium (40–69)<br>
      <span style="color:#b82828">&#9679;</span> Low (&lt;40)<br>
      <hr style="margin:6px 0">
      <b>&#9312;</b> Top-N ranked sites
    </div>
    """
    fmap.get_root().html.add_child(folium.Element(legend_html))

    #  Layer control 
    folium.LayerControl(collapsed=False).add_to(fmap)

    return fmap


# Plotly histogram 

def build_score_histogram(grid_gdf: gpd.GeoDataFrame) -> go.Figure:
    """Histogram of suitability scores with category colour bands."""
    fig = px.histogram(
        grid_gdf,
        x="suitability",
        color="category",
        color_discrete_map={"High": "#1a7a22", "Medium": "#c87a10", "Low": "#b82828"},
        nbins=30,
        labels={"suitability": "Suitability score (0–100)", "count": "# locations"},
        title="Distribution of suitability scores",
        category_orders={"category": ["High", "Medium", "Low"]},
    )
    fig.update_layout(
        bargap=0.05,
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend_title_text="Category",
        xaxis=dict(range=[0, 100]),
        font=dict(family="sans-serif", size=13),
    )
    # Vertical lines at thresholds
    for x, label in [(40, "40"), (70, "70")]:
        fig.add_vline(x=x, line_dash="dash", line_color="#888", annotation_text=label)

    return fig


# Ranking table

def build_ranking_table(grid_gdf: gpd.GeoDataFrame, top_n: int = 20) -> pd.DataFrame:
    """Return a clean ranked DataFrame for display."""
    top = grid_gdf.nlargest(top_n, "suitability").copy()
    top = top.reset_index(drop=True)
    top.index += 1  # 1-based rank

    table = pd.DataFrame({
        "Rank":             top.index,
        "Latitude":         top["latitude"].round(5),
        "Longitude":        top["longitude"].round(5),
        "Score":            top["suitability"],
        "Category":         top["category"],
        "Transport (m)":    top["dist_transport_m"].round(0).astype(int),
        "Schools (m)":      top["dist_schools_m"].round(0).astype(int),
        "Hospitals (m)":    top["dist_hospitals_m"].round(0).astype(int),
        "Roads (m)":        top["dist_roads_m"].round(0).astype(int),
        "T score":          top["score_transport"].round(3),
        "S score":          top["score_schools"].round(3),
        "H score":          top["score_hospitals"].round(3),
        "R score":          top["score_roads"].round(3),
    })
    return table
