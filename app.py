import math
import random
from datetime import datetime, timedelta

import folium
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from database import (
    Alert, AppSetting, CollectionRecord, HistoricalMetric, RouteRecord,
    SessionLocal, Vehicle, WasteBin, init_db,
)
from report_service import dataframe_csv, dataframe_excel, dataframe_pdf, dataframe_docx
from route_service import nearest_neighbour_route, route_metrics


st.set_page_config(
    page_title="SMART WASTE | City Operations",
    page_icon="♻",
    layout="wide",
    initial_sidebar_state="expanded",
)

@st.cache_resource
def initialize_database():
    init_db()

initialize_database()

GREEN = "#174B36"
EMERALD = "#24A36A"
MINT = "#EAF5EF"
CHARCOAL = "#1E2A25"


st.markdown(f"""
<style>
:root {{ --green:{GREEN}; --emerald:{EMERALD}; }}
[data-testid="stAppViewContainer"] {{ background:#F4F7F5; }}
[data-testid="stHeader"] {{ background:rgba(244,247,245,.92); }}
[data-testid="stSidebar"] {{ background:#123629; border-right:1px solid #1D503D; }}
[data-testid="stSidebar"] * {{ color:#F7FBF9; }}
[data-testid="stSidebar"] [data-testid="stRadio"] label {{
    padding:10px 12px; border-radius:10px; margin:3px 0;
}}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{
    background:#247C58;
}}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] {{
    gap:2px;
}}
.block-container {{ padding-top:1.2rem; max-width:1500px; }}
h1,h2,h3,p,span,label {{ color:{CHARCOAL}; }}
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,[data-testid="stSidebar"] span,[data-testid="stSidebar"] label {{
    color:#F7FBF9;
}}
div[data-testid="metric-container"] {{
    background:#FFFFFF; border:1px solid #E3EBE7; border-radius:16px;
    padding:16px 18px; box-shadow:0 8px 24px rgba(30,42,37,.06);
}}
[data-testid="stMetricLabel"] {{ color:#65736D; font-weight:700; }}
[data-testid="stMetricValue"] {{ color:{GREEN}; }}
.page-header {{
    background:linear-gradient(120deg,#174B36,#1F6450); border-radius:18px;
    padding:20px 24px; color:white; margin-bottom:18px;
}}
.page-header h1,.page-header p {{ color:white; margin:0; }}
.content-card {{ background:white;border:1px solid #E3EBE7;border-radius:16px;padding:16px; }}
.status-dot {{ display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px; }}
.critical {{ background:#D64545; }} .high {{ background:#EF9D32; }}
.medium {{ background:#E2BE32; }} .low {{ background:#36A269; }}
.stButton>button {{ border-radius:9px; border:1px solid #C9DAD2; }}
.stButton>button[kind="primary"] {{ background:{GREEN}; color:white; border:none; }}
</style>
""", unsafe_allow_html=True)


def seed_demo_data(db):
    if db.query(WasteBin).count() == 0:
        random.seed(42)
        locations = [
            "Koramangala 1st Block", "Koramangala 5th Block", "Vemana IT Campus",
            "Sony World Junction", "JNC Road", "NGV Gate", "80 Feet Road",
            "ST Bed Layout", "Jyoti Nivas College", "Forum Mall",
        ]
        for i in range(24):
            location = locations[i % len(locations)]
            fill = random.choice([18, 26, 42, 57, 68, 74, 83, 91])
            db.add(WasteBin(
                bin_code=f"BIN-{1001+i}",
                location=f"{location}",
                zone="Commercial" if i % 3 == 0 else "Domestic",
                latitude=12.9296 + random.uniform(-0.012, 0.012),
                longitude=77.6225 + random.uniform(-0.014, 0.014),
                capacity_liters=1100 if i % 3 == 0 else 240,
                fill_percentage=fill,
                status="Needs Collection" if fill >= 80 else "Active",
                updated_at=datetime.utcnow(),
            ))

    if db.query(Vehicle).count() == 0:
        for i in range(4):
            db.add(Vehicle(
                registration_number=f"KA-05-TR-{420+i}",
                vehicle_type="Collection Truck",
                capacity_kg=5000,
                availability="Available" if i < 3 else "In Maintenance",
                assigned_route="Zone A" if i < 3 else "Unassigned",
                distance_travelled_km=118.4 - i * 9.3,
                fuel_consumed_liters=14.8 - i * 0.9,
                collection_status="On Route" if i < 2 else "Idle",
                latitude=12.9296 + (i - 1) * 0.004,
                longitude=77.6225 + i * 0.003,
            ))

    if db.query(HistoricalMetric).count() == 0:
        random.seed(7)
        for day in range(30, 0, -1):
            db.add(HistoricalMetric(
                date=datetime.utcnow() - timedelta(days=day),
                waste_collected_kg=random.randint(750, 1450),
                distance_km=random.randint(92, 170),
                fuel_liters=random.randint(12, 22),
                co2_saved_kg=random.randint(20, 55),
            ))

    if db.query(Alert).count() == 0:
        bins = db.query(WasteBin).all()
        for bin_item in [b for b in bins if b.fill_percentage >= 80][:5]:
            db.add(Alert(
                alert_type="Critical Fill Level",
                severity="Critical",
                timestamp=datetime.utcnow() - timedelta(minutes=bin_item.id * 7),
                related_id=bin_item.bin_code,
                description=f"{bin_item.bin_code} at {bin_item.location} is at {bin_item.fill_percentage:.0f}% capacity.",
                resolved=False,
            ))

    defaults = {
        "warning_threshold": "60", "critical_threshold": "80",
        "fuel_economy_km_l": "8", "fuel_price_inr": "96.5",
        "co2_per_liter": "2.68",
    }
    for key, value in defaults.items():
        if not db.query(AppSetting).filter_by(key=key).first():
            db.add(AppSetting(key=key, value=value))
    db.commit()


def get_settings(db):
    settings = {row.key: row.value for row in db.query(AppSetting).all()}
    return {key: float(value) for key, value in settings.items()}


def bin_fill_status(fill):
    if fill >= 80:
        return "Critical", "critical"
    if fill >= 60:
        return "High", "high"
    if fill >= 40:
        return "Medium", "medium"
    return "Low", "low"


def page_header(title, subtitle):
    st.markdown(
        f'<div class="page-header"><h1 style="font-size:28px">{title}</h1>'
        f'<p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def kpi_card(label, value, help_text, icon):
    st.metric(f"{icon}  {label}", value, help_text)


db = SessionLocal()
seed_demo_data(db)

with st.sidebar:
    st.markdown("<h2 style='margin-bottom:2px'>SMART WASTE</h2>", unsafe_allow_html=True)
    st.caption("INTELLIGENT CITY OPERATIONS")
    st.markdown("---")
    page = st.radio(
        "Navigation",
        [
            "Dashboard Overview", "Smart City Map", "Waste Bin Management",
            "Route Optimization", "Vehicle Management", "Analytics & Reports",
            "Alerts & Notifications", "Settings",
        ],
        label_visibility="collapsed",
    )
    st.markdown("---")
    st.caption("System status")
    st.markdown('<span class="status-dot low"></span><b>All systems operational</b>', unsafe_allow_html=True)
    st.caption(datetime.now().strftime("%d %b %Y • %H:%M"))


bins = db.query(WasteBin).all()
vehicles = db.query(Vehicle).all()
alerts = db.query(Alert).all()

if page == "Dashboard Overview":
    page_header("Dashboard Overview", "City-wide waste operations performance")
    now = datetime.now()
    critical_count = sum(b.fill_percentage >= 80 for b in bins)
    avg_fill = sum(b.fill_percentage for b in bins) / len(bins) if bins else 0
    metrics = db.query(HistoricalMetric).all()
    total_collected = sum(m.waste_collected_kg for m in metrics[-7:])
    total_distance = sum(m.distance_km for m in metrics[-7:])
    total_fuel = sum(m.fuel_liters for m in metrics[-7:])
    co2_saved = sum(m.co2_saved_kg for m in metrics[-7:])

    c1, c2, c3, c4 = st.columns(4)
    with c1: kpi_card("Total Waste Bins", f"{len(bins):,}", "Registered assets", "◉")
    with c2: kpi_card("Waste Collected", f"{total_collected:,.0f} kg", "Last 7 days • recorded", "♻")
    with c3: kpi_card("Average Fill", f"{avg_fill:.1f}%", "Across all bins", "◔")
    with c4: kpi_card("Critical Bins", f"{critical_count}", "At or above 80%", "!")

    c1, c2, c3, c4 = st.columns(4)
    with c1: kpi_card("Active Vehicles", f"{sum(v.availability == 'Available' for v in vehicles)}", "Ready for dispatch", "▣")
    with c2: kpi_card("Distance Travelled", f"{total_distance:,.0f} km", "Last 7 days • recorded", "↗")
    with c3: kpi_card("Fuel Consumption", f"{total_fuel:,.0f} L", "Estimated fleet usage", "◉")
    with c4: kpi_card("CO₂ Saved", f"{co2_saved:,.0f} kg", "Optimized-route estimate", "↓")

    left, right = st.columns([2, 1])
    with left:
        history = pd.DataFrame([{
            "Date": m.date.strftime("%d %b"), "Waste Collected (kg)": m.waste_collected_kg
        } for m in metrics])
        fig = px.area(history, x="Date", y="Waste Collected (kg)", markers=True)
        fig.update_traces(line_color=EMERALD, fillcolor="rgba(36,163,106,.12)")
        fig.update_layout(paper_bgcolor="white", plot_bgcolor="white", height=330,
                          margin=dict(l=20,r=20,t=20,b=20))
        st.plotly_chart(fig, use_container_width=True)
    with right:
        distribution = pd.DataFrame({
            "Status": ["Low", "Medium", "High", "Critical"],
            "Bins": [
                sum(b.fill_percentage < 40 for b in bins),
                sum(40 <= b.fill_percentage < 60 for b in bins),
                sum(60 <= b.fill_percentage < 80 for b in bins),
                critical_count,
            ],
        })
        fig = px.pie(distribution, names="Status", values="Bins", hole=.68,
                       color="Status", color_discrete_map={"Low":"#36A269","Medium":"#E2BE32","High":"#EF9D32","Critical":"#D64545"})
        fig.update_layout(showlegend=True, height=330, margin=dict(l=20,r=20,t=20,b=20))
        st.plotly_chart(fig, use_container_width=True)

elif page == "Smart City Map":
    page_header("Smart City Map", "Live spatial view of bins, vehicles, and routes")
    filter_choice = st.segmented_control("Fill level", ["All", "Low", "Medium", "High", "Critical"], default="All")
    search = st.text_input("Search bin ID or location", placeholder="e.g. BIN-1001 or Koramangala")

    filtered = []
    for b in bins:
        status, _ = bin_fill_status(b.fill_percentage)
        matches_search = not search or search.lower() in b.bin_code.lower() or search.lower() in b.location.lower()
        matches_filter = filter_choice == "All" or status == filter_choice
        if matches_search and matches_filter:
            filtered.append(b)

    m = folium.Map(location=(12.9296, 77.6225), zoom_start=14, tiles="CartoDB positron")
    for b in filtered:
        status, css_status = bin_fill_status(b.fill_percentage)
        color = {"Critical":"#D64545","High":"#EF9D32","Medium":"#E2BE32","Low":"#36A269"}[status]
        folium.CircleMarker(
            [b.latitude, b.longitude], radius=7, color=color, fill=True,
            fill_color=color, fill_opacity=.9,
            popup=folium.Popup(
                f"<b>{b.bin_code}</b><br>{b.location}<br>"
                f"Fill: {b.fill_percentage:.0f}%<br>Capacity: {b.capacity_liters} L<br>Status: {status}",
                max_width=240,
            ),
        ).add_to(m)

    for v in vehicles:
        folium.Marker(
            [v.latitude, v.longitude],
            popup=f"<b>{v.registration_number}</b><br>{v.availability}<br>{v.collection_status}",
            icon=folium.Icon(color="green", icon="truck", prefix="fa"),
        ).add_to(m)

    optimized, dist = nearest_neighbour_route(
        (12.9296, 77.6225),
        [{"latitude": b.latitude, "longitude": b.longitude, "fill_percentage": b.fill_percentage, "bin_code": b.bin_code}
         for b in bins if b.fill_percentage >= 60],
    )
    coords = [(12.9296, 77.6225)] + [(b["latitude"], b["longitude"]) for b in optimized] + [(12.9296, 77.6225)]
    folium.PolyLine(coords, color="#24A36A", weight=5, opacity=.85,
                    tooltip=f"Priority route • {dist:.1f} km").add_to(m)
    folium.Marker((12.9296, 77.6225), tooltip="Depot", icon=folium.Icon(color="darkgreen", icon="home", prefix="fa")).add_to(m)
    st_folium(m, height=540, use_container_width=True)

elif page == "Waste Bin Management":
    page_header("Waste Bin Management", "Asset registry, fill levels, and collection status")
    search = st.text_input("Search bins", placeholder="Search ID or location")
    fill_filter = st.selectbox("Fill level", ["All", "Low (<40%)", "Medium (40-59%)", "High (60-79%)", "Critical (80%+)"])
    shown = [b for b in bins if (not search or search.lower() in b.bin_code.lower() or search.lower() in b.location.lower())]
    if fill_filter != "All":
        ranges = {"Low (<40%)": (0,40), "Medium (40-59%)": (40,60), "High (60-79%)": (60,80), "Critical (80%+)": (80,101)}
        lo, hi = ranges[fill_filter]
        shown = [b for b in shown if lo <= b.fill_percentage < hi]

    if st.button("＋ Add Waste Bin", type="primary"):
        st.session_state["show_bin_form"] = True
    if st.session_state.get("show_bin_form"):
        with st.form("add_bin"):
            c1,c2,c3 = st.columns(3)
            code=c1.text_input("Bin ID")
            location=c2.text_input("Location")
            zone=c3.selectbox("Zone", ["Domestic","Commercial"])
            c1,c2,c3,c4 = st.columns(4)
            lat=c1.number_input("Latitude", value=12.9296, format="%.6f")
            lon=c2.number_input("Longitude", value=77.6225, format="%.6f")
            capacity=c3.number_input("Capacity (L)", min_value=20, value=240)
            fill=c4.number_input("Fill (%)", min_value=0.0, max_value=100.0, value=25.0)
            submitted=st.form_submit_button("Save Bin")
            if submitted:
                if not code.strip() or not location.strip():
                    st.error("Bin ID and location are required.")
                elif db.query(WasteBin).filter_by(bin_code=code.strip()).first():
                    st.error("This bin ID already exists.")
                else:
                    db.add(WasteBin(bin_code=code.strip().upper(), location=location.strip(), zone=zone,
                                    latitude=lat, longitude=lon, capacity_liters=int(capacity),
                                    fill_percentage=fill, status="Needs Collection" if fill>=80 else "Active"))
                    db.commit()
                    st.success("Waste bin added.")
                    st.session_state["show_bin_form"] = False
                    st.rerun()

    rows = [{
        "Bin ID": b.bin_code, "Location": b.location, "Zone": b.zone,
        "Fill %": round(b.fill_percentage,1), "Capacity (L)": b.capacity_liters,
        "Status": b.status,
    } for b in shown]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

elif page == "Route Optimization":
    page_header("Route Optimization", "Traditional baseline versus priority-aware optimized dispatch")
    settings = get_settings(db)
    urgent = [b for b in bins if b.fill_percentage >= settings["critical_threshold"]]
    selected = st.multiselect(
        "Collection targets",
        options=[b.bin_code for b in bins],
        default=[b.bin_code for b in urgent],
    )
    targets = [b for b in bins if b.bin_code in selected]

    if st.button("Run Route Optimization", type="primary"):
        traditional_data = [{"latitude":b.latitude,"longitude":b.longitude,"fill_percentage":b.fill_percentage,"bin_code":b.bin_code} for b in bins]
        optimized_data = [{"latitude":b.latitude,"longitude":b.longitude,"fill_percentage":b.fill_percentage,"bin_code":b.bin_code} for b in targets]
        _, trad_dist = nearest_neighbour_route((12.9296,77.6225), traditional_data)
        _, opt_dist = nearest_neighbour_route((12.9296,77.6225), optimized_data)
        trad = route_metrics(trad_dist, settings["fuel_economy_km_l"], settings["fuel_price_inr"], settings["co2_per_liter"])
        opt = route_metrics(opt_dist, settings["fuel_economy_km_l"], settings["fuel_price_inr"], settings["co2_per_liter"])

        c1,c2,c3,c4,c5 = st.columns(5)
        c1.metric("Traditional", f"{trad['distance_km']:.1f} km")
        c2.metric("Optimized", f"{opt['distance_km']:.1f} km")
        c3.metric("Distance Saved", f"{max(0,trad['distance_km']-opt['distance_km']):.1f} km")
        c4.metric("Cost Saved", f"₹{max(0,trad['cost']-opt['cost']):.2f}")
        c5.metric("CO₂ Saved", f"{max(0,trad['co2_kg']-opt['co2_kg']):.2f} kg")

        comparison = pd.DataFrame([
            {"Route":"Traditional","Distance (km)":trad["distance_km"],"Fuel (L)":trad["fuel_liters"],"Cost (₹)":trad["cost"]},
            {"Route":"Optimized","Distance (km)":opt["distance_km"],"Fuel (L)":opt["fuel_liters"],"Cost (₹)":opt["cost"]},
        ])
        st.plotly_chart(px.bar(comparison, x="Route", y="Distance (km)", color="Route",
                               color_discrete_map={"Traditional":"#9AA9A2","Optimized":"#24A36A"},
                               text_auto=".1f"), use_container_width=True)

        m = folium.Map(location=(12.9296,77.6225), zoom_start=14, tiles="CartoDB positron")
        opt_route,_ = nearest_neighbour_route((12.9296,77.6225), optimized_data)
        coords=[(12.9296,77.6225)]+[(b["latitude"],b["longitude"]) for b in opt_route]+[(12.9296,77.6225)]
        folium.PolyLine(coords,color="#24A36A",weight=5,tooltip="Optimized route").add_to(m)
        for b in targets:
            folium.CircleMarker([b.latitude,b.longitude],radius=7,color="#D64545",fill=True,fill_opacity=.9,
                                popup=f"{b.bin_code} • {b.fill_percentage:.0f}%").add_to(m)
        st_folium(m,height=430,use_container_width=True)
        db.add(RouteRecord(name="Priority Dispatch",route_type="Optimized",distance_km=opt["distance_km"],
                           estimated_time_minutes=opt["estimated_time_minutes"],fuel_liters=opt["fuel_liters"],
                           cost=opt["cost"],co2_kg=opt["co2_kg"]))
        db.commit()

elif page == "Vehicle Management":
    page_header("Vehicle Management", "Fleet capacity, assignment, availability, and performance")
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Fleet Size",len(vehicles))
    c2.metric("Available",sum(v.availability=="Available" for v in vehicles))
    c3.metric("On Route",sum(v.collection_status=="On Route" for v in vehicles))
    c4.metric("Assigned Capacity",f"{sum(v.capacity_kg for v in vehicles):,.0f} kg")
    rows=[{"Registration":v.registration_number,"Type":v.vehicle_type,"Capacity (kg)":v.capacity_kg,
           "Availability":v.availability,"Route":v.assigned_route or "Unassigned",
           "Distance (km)":v.distance_travelled_km,"Fuel (L)":v.fuel_consumed_liters,
           "Status":v.collection_status} for v in vehicles]
    st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
    with st.expander("Add vehicle"):
        with st.form("vehicle_form"):
            registration=st.text_input("Registration number")
            c1,c2,c3=st.columns(3)
            capacity=c1.number_input("Capacity (kg)",100.0,50000.0,5000.0)
            availability=c2.selectbox("Availability",["Available","In Maintenance","Offline"])
            status=c3.selectbox("Collection status",["Idle","Loading","On Route","Completed"])
            if st.form_submit_button("Save Vehicle"):
                if not registration.strip():
                    st.error("Registration number is required.")
                elif db.query(Vehicle).filter_by(registration_number=registration.strip().upper()).first():
                    st.error("This vehicle is already registered.")
                else:
                    db.add(Vehicle(registration_number=registration.strip().upper(),capacity_kg=capacity,
                                   availability=availability,collection_status=status))
                    db.commit();st.success("Vehicle added.");st.rerun()

elif page == "Analytics & Reports":
    page_header("Analytics & Reports", "Operational trends, comparisons, and downloadable reports")
    period=st.segmented_control("Period",["7 days","30 days","All"],default="30 days")
    metrics=db.query(HistoricalMetric).all()
    if period=="7 days": metrics=metrics[-7:]
    elif period=="30 days": metrics=metrics[-30:]
    history=pd.DataFrame([{"Date":m.date.strftime("%d %b"),"Waste (kg)":m.waste_collected_kg,
                           "Distance (km)":m.distance_km,"Fuel (L)":m.fuel_liters,"CO₂ Saved (kg)":m.co2_saved_kg} for m in metrics])
    left,right=st.columns(2)
    with left:
        st.plotly_chart(px.area(history,x="Date",y="Waste (kg)",markers=True),use_container_width=True)
    with right:
        st.plotly_chart(px.bar(history,x="Date",y=["Fuel (L)","CO₂ Saved (kg)"],barmode="group"),use_container_width=True)

    bin_rows=[{"Bin":b.bin_code,"Fill %":b.fill_percentage,"Zone":b.zone,"Status":bin_fill_status(b.fill_percentage)[0]} for b in bins]
    bin_df=pd.DataFrame(bin_rows)
    c1,c2=st.columns(2)
    with c1:
        st.plotly_chart(px.histogram(bin_df,x="Fill %",nbins=10,color="Zone"),use_container_width=True)
    with c2:
        priority=bin_df["Status"].value_counts().rename_axis("Priority").reset_index(name="Bins")
        st.plotly_chart(px.bar(priority,x="Priority",y="Bins",color="Priority",
                               color_discrete_map={"Low":"#36A269","Medium":"#E2BE32","High":"#EF9D32","Critical":"#D64545"}),
                        use_container_width=True)

    st.subheader("Download Reports")
    report_type=st.selectbox("Report",["Waste Collection","Route Optimization","Vehicle Performance","Monthly Analytics"])
    report_df={"Waste Collection":bin_df,"Route Optimization":pd.DataFrame([{
        "Metric":"Route Records","Records":db.query(RouteRecord).count(),
        "Critical Bins":sum(b.fill_percentage>=80 for b in bins)}]),
               "Vehicle Performance":pd.DataFrame([{"Registration":v.registration_number,"Distance (km)":v.distance_travelled_km,
                                                    "Fuel (L)":v.fuel_consumed_liters,"Status":v.collection_status} for v in vehicles]),
               "Monthly Analytics":history}[report_type]
    c1,c2,c3,c4=st.columns(4)
    c1.download_button("CSV",dataframe_csv(report_df),file_name=f"{report_type.lower().replace(' ','_')}.csv",mime="text/csv")
    c2.download_button("Excel",dataframe_excel(report_df),file_name=f"{report_type.lower().replace(' ','_')}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    c3.download_button("PDF",dataframe_pdf(report_type,report_df),file_name=f"{report_type.lower().replace(' ','_')}.pdf",
                       mime="application/pdf")
    c4.download_button("DOCX",dataframe_docx(report_type,report_df),
                       file_name=f"{report_type.lower().replace(' ','_')}.docx",
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

elif page == "Alerts & Notifications":
    page_header("Alerts & Notifications", "Operational incidents and collection exceptions")
    unresolved=sum(not a.resolved for a in alerts)
    c1,c2,c3=st.columns(3)
    c1.metric("Unread Alerts",unresolved)
    c2.metric("Critical",sum(a.severity=="Critical" and not a.resolved for a in alerts))
    c3.metric("Resolved",sum(a.resolved for a in alerts))
    for alert in sorted(alerts,key=lambda a:a.timestamp,reverse=True):
        with st.container(border=True):
            c1,c2,c3=st.columns([2,2,1])
            c1.markdown(f"**{alert.alert_type}**")
            c2.markdown(f"{alert.related_id or 'System'} • {alert.timestamp.strftime('%d %b %Y, %H:%M')}")
            if alert.resolved:
                c3.success("Resolved")
            else:
                c3.markdown(f"**{alert.severity}**")
            st.write(alert.description)
            if not alert.resolved and c3.button("Mark resolved",key=f"resolve_{alert.id}"):
                alert.resolved=True
                db.commit()
                st.rerun()

elif page == "Settings":
    page_header("Settings", "Operational thresholds and application assumptions")
    settings={row.key:row for row in db.query(AppSetting).all()}
    with st.form("settings_form"):
        c1,c2=st.columns(2)
        warning=c1.number_input("High-fill warning (%)",0,100,float(settings["warning_threshold"].value))
        critical=c2.number_input("Critical-fill threshold (%)",0,100,float(settings["critical_threshold"].value))
        c1,c2,c3=st.columns(3)
        economy=c1.number_input("Fuel economy (km/L)",0.1,50.0,float(settings["fuel_economy_km_l"].value))
        fuel_price=c2.number_input("Diesel price (₹/L)",0.0,500.0,float(settings["fuel_price_inr"].value))
        co2=c3.number_input("CO₂ factor (kg/L)",0.0,10.0,float(settings["co2_per_liter"].value))
        if st.form_submit_button("Save Settings",type="primary"):
            if warning >= critical:
                st.error("High-fill warning must be lower than the critical threshold.")
            else:
                values={"warning_threshold":warning,"critical_threshold":critical,
                        "fuel_economy_km_l":economy,"fuel_price_inr":fuel_price,"co2_per_liter":co2}
                for key,value in values.items():
                    settings[key].value=str(value)
                db.commit()
                st.success("Settings saved.")

db.close()
