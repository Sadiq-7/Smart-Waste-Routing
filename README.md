# Smart Waste Routing

🚀 **Live Website:** [Click here to access Smart Waste Routing](https://smart-waste-routing-tfp88e5dkbfnqvscoeofoa.streamlit.app/)

SMART WASTE is a modern Streamlit dashboard for monitoring waste bins, planning collection routes,
managing vehicles and alerts, reviewing analytics, and exporting operational reports. It preserves the
existing OSMnx and OR-Tools prototype while adding a persistent SQLite data layer and commercial SaaS interface.

## Problem statement

Fixed waste collection schedules increase unnecessary travel, fuel consumption, labour cost, and carbon
emissions. SMART WASTE provides a fill-level-aware dashboard and route planning workflow to improve dispatch
decisions for municipal and campus operations.

## Objectives

- Centralize waste-bin, vehicle, route, alert, and collection data.
- Visualize bin fill levels and collection vehicles on an interactive map.
- Prioritize critical and warning bins during route planning.
- Compare traditional and optimized route assumptions.
- Provide analytics and downloadable operational reports.
- Keep the implementation modular for later PostgreSQL or real-time GPS integration.

## Key features

- Premium responsive Streamlit interface with eight navigation sections.
- KPI dashboard for bins, collected waste, fill levels, fleet activity, fuel, distance, and CO2.
- Interactive Folium map with fill-level markers, vehicle markers, and optimized route overlays.
- Waste-bin CRUD, search, filtering, validation, and collection status.
- Priority-aware nearest-neighbour route heuristic and traditional-route comparison.
- Vehicle CRUD and fleet performance information.
- Plotly trend, distribution, priority, and comparison charts.
- SQLite-backed alerts, with resolution workflow.
- Configurable fill thresholds, fuel economy, fuel cost, and CO2 assumptions.
- CSV, Excel, PDF, and DOCX report downloads.
- Existing command-line OSMnx/OR-Tools prototype and DOCX report generator remain available.

## Technology stack

- Python 3.10+
- Streamlit
- SQLAlchemy and SQLite
- Folium and streamlit-folium
- NetworkX, OSMnx, and Google OR-Tools
- Pandas
- Plotly
- OpenPyXL
- ReportLab
- python-docx

## Architecture

```text
app.py               Streamlit frontend and page orchestration
database.py          SQLAlchemy models and SQLite initialization
route_service.py     Haversine and priority-aware route heuristics
report_service.py    CSV, Excel, PDF, and DOCX exports
smart_waste_routing.py  Existing OSMnx/OR-Tools command-line prototype
report_generator.py Existing formatted DOCX report generator
requirements.txt     Python dependencies
smart_waste.db       SQLite database (created locally when the app starts)
```

## Database structure

| Table | Purpose |
|---|---|
| `waste_bins` | Bin identifiers, location, capacity, fill, zone, and status |
| `vehicles` | Fleet registration, capacity, availability, GPS sample, and route status |
| `collection_records` | Waste collection events and vehicle/bin relationships |
| `route_records` | Distance, fuel, cost, CO2, and route timing results |
| `alerts` | Severity, timestamps, related assets, descriptions, and resolution |
| `historical_metrics` | Daily waste, distance, fuel, and CO2 analytics |
| `app_settings` | Configurable operational thresholds and assumptions |

Set `SMART_WASTE_DB` to an absolute SQLite path before startup to change the database location.

## Installation

On Windows:

```powershell
cd "C:\Users\Mohammed Sadiq\Downloads\smart-waste-routing-main\smart-waste-routing-main"
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On macOS or Linux:

```bash
cd /path/to/smart-waste-routing-main
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run the application

Recommended:

```bash
python -m streamlit run app.py
```

Open the local URL printed by Streamlit, normally `http://localhost:8501`.

The app creates and seeds `smart_waste.db` only when required tables are empty.

## Run the original command-line prototype

```bash
python smart_waste_routing.py
```

This requires internet access to download the OSMnx road network. It generates
`traditional_baseline.html`, `smart_city_dispatch.html`, and `Smart_Waste_Routing_Report.docx`.

## Screenshots

Add dashboard screenshots to a `screenshots/` folder and link them here for presentations.

## Route and analytics notes

- Dashboard, map, and seeded analytics use clearly separated recorded or simulated project data.
- The Streamlit priority route uses a nearest-neighbour heuristic with critical-bin priority.
- It is not a globally optimal route.
- The original prototype's OR-Tools TSP remains available in `smart_waste_routing.py`.
- Real-time GPS, vehicle telemetry, and network travel-time feeds require external integrations.

## Future enhancements

- PostgreSQL migration
- Authentication and role-based access
- Live GPS/IoT bin sensor integration
- Capacity-constrained multi-vehicle OR-Tools routing
- Real road-network shortest paths inside the Streamlit route page
- Automated alert notifications
- Cloud deployment and scheduled report generation
