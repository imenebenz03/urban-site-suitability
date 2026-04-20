# Urban Site Suitability Recommender

## Overview

This project is a proof of concept for a spatial decision-support system designed to evaluate the suitability of locations within a city for residential development. The system uses publicly available geospatial data to measure how well different areas are served by key infrastructure and assigns each location a suitability score.

The aim of the project is to demonstrate how urban data can be collected, processed, and transformed into a clear and interpretable framework that supports planning decisions.

---

## Project Description

The system analyzes a selected city by generating a set of candidate locations and evaluating each one based on its accessibility to important services and infrastructure. These include schools, healthcare facilities, public transport stops, and road networks.

Each candidate location is assessed by calculating its distance to the nearest feature in each category. These distances are then converted into normalized accessibility scores and combined into a final suitability score using a weighted model.

The results are presented through an interactive dashboard that allows users to explore spatial patterns, compare locations, and test different planning priorities.

---

## Data Collection

All spatial data used in this project was collected programmatically from OpenStreetMap using the OSMnx Python library.

The system extracts the following datasets for a given city:

* School locations
* Healthcare facilities (hospitals and clinics)
* Public transport stops
* Road network data

The data is retrieved in geospatial format and processed using GeoPandas. All datasets are converted into a consistent coordinate reference system (British National Grid) to ensure accurate distance calculations in meters.

---

## Methodology

### 1. Study Area Definition

The system begins by defining the boundary of the selected city. This boundary is used to limit all subsequent analysis to the relevant geographic area.

---

### 2. Candidate Location Generation

A grid of evenly spaced points is generated across the city boundary. Each point represents a candidate location to be evaluated.

Points that fall outside the city boundary are removed, ensuring that all candidate locations lie within the study area.

---

### 3. Distance Calculation

For each candidate point, the system calculates the distance to the nearest feature in each category:

* nearest school
* nearest healthcare facility
* nearest public transport stop
* nearest road

Distances are calculated in meters using projected spatial coordinates.

---

### 4. Normalization

The raw distance values are normalized to ensure that they can be compared and combined. Since shorter distances indicate better accessibility, the values are transformed so that higher normalized scores represent better access.

---

### 5. Scoring Model

A weighted scoring model is used to compute a final suitability score for each candidate location. The model combines the normalized accessibility scores for all criteria.

Users can define the relative importance of each factor by adjusting weights for:

* transport accessibility
* school accessibility
* healthcare accessibility
* road accessibility

The final score represents an accessibility-based suitability measure for each location.

---

### 6. Ranking and Classification

All candidate locations are ranked according to their final suitability scores. Higher scores indicate locations with better access to infrastructure.

The system can also group locations into categories such as high, medium, and low suitability for easier interpretation.

---

### 7. Visualization

The results are displayed through an interactive web application built with Streamlit. The interface includes:

* a map showing candidate locations with color-coded suitability levels
* a ranked table of top locations
* a distribution of scores
* an option to export results as a CSV file

Users can adjust the weights of each criterion and immediately see how the results change.

---

## Inputs

* City name or study area
* OpenStreetMap spatial data (schools, healthcare, transport, roads)
* User-defined weights for each criterion

---

## Outputs

* Suitability score for each candidate location
* Ranked list of locations
* Interactive map visualization
* Score distribution analysis
* Exportable dataset

---

## System Architecture

The project is structured as a modular pipeline:

* data_loader: handles data collection and preprocessing
* grid_generator: creates candidate locations across the study area
* scorer: computes distances, normalization, and suitability scores
* visualizer: generates maps and charts
* app: integrates all components into an interactive interface

This modular design allows each stage of the workflow to be developed and tested independently.

---

## Limitations

This project focuses on accessibility-based suitability and does not include several real-world planning constraints such as:

* zoning regulations
* land ownership
* flood risk or environmental restrictions
* existing land use

As a result, the system identifies candidate locations based on accessibility rather than confirming actual developable sites.

---

## Future Work

Future improvements could include:

* integrating environmental and regulatory constraints
* using parcel-level data instead of grid-based points
* incorporating travel time instead of straight-line distance
* adding population density and demand indicators
* extending the model with machine learning approaches

---

## Conclusion

This project demonstrates how geospatial data and a simple multi-criteria scoring model can be combined to evaluate urban locations in a structured and interpretable way. It provides a foundation for building more advanced decision-support tools for urban planning.
