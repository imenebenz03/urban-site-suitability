"""
AI-Powered Urban Site Suitability Recommender
Main Streamlit application entry point.
"""

import streamlit as st

st.set_page_config(
    page_title="Urban Site Suitability Recommender",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

from utils.data_loader import load_city_data
from utils.grid_generator import generate_grid
from utils.scorer import compute_distances, normalize_scores, compute_suitability
from utils.visualizer import build_folium_map, build_score_histogram, build_ranking_table
import pandas as pd

# Sidebar

st.sidebar.title("🏙️ Urban Suitability Tool")
st.sidebar.markdown("---")

city = st.sidebar.selectbox(
    "Select city",
    ["Bristol", "Manchester", "Leeds"],
    index=0,
)

st.sidebar.markdown("### Grid resolution")
grid_spacing = st.sidebar.slider(
    "Point spacing (metres)", min_value=300, max_value=1000, value=500, step=100,
    help="Smaller = more candidate points, slower to compute."
)

st.sidebar.markdown("---")
st.sidebar.markdown("### Criteria weights")
st.sidebar.caption("Values are auto-normalised to sum to 1.0")

w_transport = st.sidebar.slider("🚌 Transport", 0, 100, 40)
w_schools   = st.sidebar.slider("🏫 Schools",   0, 100, 30)
w_hospitals = st.sidebar.slider("🏥 Hospitals", 0, 100, 20)
w_roads     = st.sidebar.slider("🛣️  Roads",     0, 100, 10)

total_w = w_transport + w_schools + w_hospitals + w_roads
if total_w == 0:
    st.sidebar.error("At least one weight must be > 0")
    st.stop()

weights = {
    "transport": w_transport / total_w,
    "schools":   w_schools   / total_w,
    "hospitals": w_hospitals / total_w,
    "roads":     w_roads     / total_w,
}

st.sidebar.markdown(f"""
<small>
Effective weights after normalisation:<br>
Transport: **{weights['transport']:.2f}** | Schools: **{weights['schools']:.2f}**<br>
Hospitals: **{weights['hospitals']:.2f}** | Roads: **{weights['roads']:.2f}**
</small>
""", unsafe_allow_html=True)

st.sidebar.markdown("---")
show_poi = st.sidebar.checkbox("Show POI markers on map", value=True)
top_n     = st.sidebar.slider("Top N locations to highlight", 5, 50, 20)

#  Main panel 

st.title(f"🏙️ Urban Site Suitability - {city}")
st.markdown(
    "Candidate locations across the city are scored by proximity to transport, schools, "
    "hospitals, and roads. Adjust the sidebar weights to simulate different planning "
    "priorities. **This is a first-stage screening tool for site suitability — not a "
    "final land-allocation tool.** Points represent candidate locations for evaluation "
    "and do not account for planning constraints, land ownership, or physical "
    "developability."
)

# Load data with spinner
with st.spinner(f"Loading OpenStreetMap data for {city}…"):
    poi_data, city_boundary = load_city_data(city)

with st.spinner("Generating candidate grid…"):
    grid_gdf = generate_grid(city_boundary, spacing_m=grid_spacing)

with st.spinner("Computing accessibility scores…"):
    grid_gdf = compute_distances(grid_gdf, poi_data)
    grid_gdf = normalize_scores(grid_gdf)
    grid_gdf = compute_suitability(grid_gdf, weights)

# KPI row

col1, col2, col3, col4 = st.columns(4)
high  = (grid_gdf["suitability"] >= 70).sum()
med   = ((grid_gdf["suitability"] >= 40) & (grid_gdf["suitability"] < 70)).sum()
low   = (grid_gdf["suitability"] < 40).sum()
avg_s = grid_gdf["suitability"].mean()

col1.metric("Candidate points", len(grid_gdf))
col2.metric("🟢 High (≥70)", int(high))
col3.metric("🟡 Medium (40–69)", int(med))
col4.metric("🔴 Low (<40)", int(low))

st.markdown("---")

# Map

tab_map, tab_rank, tab_hist, tab_data = st.tabs(
    ["🗺️ Interactive Map", "🏆 Rankings", "📊 Score Distribution", "📋 Raw Data"]
)

with tab_map:
    st.markdown(f"**Average suitability score: {avg_s:.1f} / 100**")
    fmap = build_folium_map(grid_gdf, poi_data, show_poi=show_poi, top_n=top_n)
    # Render folium map
    from streamlit_folium import st_folium
    st_folium(fmap, width=None, height=600, returned_objects=[])

with tab_rank:
    st.markdown(f"### Top {top_n} most suitable locations")
    ranking_df = build_ranking_table(grid_gdf, top_n=top_n)
    st.dataframe(ranking_df, use_container_width=True, hide_index=True)

with tab_hist:
    st.markdown("### Distribution of suitability scores")
    fig = build_score_histogram(grid_gdf)
    st.plotly_chart(fig, use_container_width=True)

with tab_data:
    st.markdown("### All candidate points")
    display_cols = [
        "latitude", "longitude", "suitability", "category",
        "dist_transport_m", "dist_schools_m", "dist_hospitals_m", "dist_roads_m",
        "score_transport", "score_schools", "score_hospitals", "score_roads",
    ]
    export_df = grid_gdf[display_cols].copy().sort_values("suitability", ascending=False)
    st.dataframe(export_df.round(2), use_container_width=True, hide_index=True)

    csv = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "⬇️ Download results as CSV",
        data=csv,
        file_name=f"{city.lower()}_suitability_results.csv",
        mime="text/csv",
    )

st.markdown("---")
st.caption(
    "Data: © OpenStreetMap contributors. "
    "Built with OSMnx · GeoPandas · Folium · Streamlit. "
    "Distances calculated in metres using projected British National Grid coordinates (EPSG:27700). "
    "Road distances measured to the nearest point on the road line geometry. "
    "This tool produces a suitability surface for first-stage screening only — "
    "future versions would integrate flood risk, land constraints, and planning policy."
)
