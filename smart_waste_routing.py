import os
import sys
import traceback
import random
import osmnx as ox
import networkx as nx
import folium
from folium.plugins import Draw
import pandas as pd
import time
from ortools.constraint_solver import routing_enums_pb2, pywrapcp

from report_generator import ReportGenerator


# --- UTILITY: Graph Connectivity Fix ---

def get_largest_component(G):
    try:
        return ox.utils_graph.get_largest_component(G, strongly=True)
    except Exception:
        return ox.truncate.largest_component(G, strongly=True)


# --- UTILITY: Intersection Count Per Node (version-safe) ---

def get_streets_per_node(G):
    """Returns {node_id: number_of_streets_meeting_there}. Falls back to
    plain undirected degree if osmnx's own helper isn't available."""
    try:
        return ox.stats.streets_per_node(G)
    except Exception:
        try:
            return ox.utils_graph.count_streets_per_node(G)
        except Exception:
            return dict(G.to_undirected().degree())


class SmartWasteProject:
    # Diesel emission factor for a municipal collection truck (kg CO2 per liter)
    CO2_PER_LITER = 2.68

    def __init__(self, center_coords):
        self.center = center_coords
        print("Fetching Real-World Road Network for Koramangala...", flush=True)
        # dist=1000 keeps it fast but covers the Vemana IT area well
        G = ox.graph_from_point(center_coords, dist=1000, network_type='drive')
        self.G = get_largest_component(G)
        self.nodes = list(self.G.nodes)
        self.depot = ox.distance.nearest_nodes(self.G, center_coords[1], center_coords[0])
        self.bins = []
        self.fuel_price = 96.50  # INR per Liter

    def generate_planner_ui(self):
        """Generates a map to click and get coordinates, for manual bin placement."""
        m = folium.Map(location=self.center, zoom_start=16)
        Draw(export=True).add_to(m)
        folium.Marker(self.center, popup="DEPOT", icon=folium.Icon(color='black')).add_to(m)
        m.add_child(folium.LatLngPopup())
        m.save("planner_ui.html")
        print("UI Generated: Open 'planner_ui.html' to get coordinates.")

    def load_bins(self, coord_list):
        """Manual bin placement from a list of (lat, lon) tuples, kept for
        cases where you want to place bins yourself instead of auto-placing
        them at intersections."""
        self.bins = []
        for i, (lat, lon) in enumerate(coord_list):
            node_id = ox.distance.nearest_nodes(self.G, lon, lat)
            zone = 'Commercial' if i % 3 == 0 else 'Domestic'
            self.bins.append({
                'id': i, 'node': node_id,
                'lat': self.G.nodes[node_id]['y'], 'lon': self.G.nodes[node_id]['x'],
                'zone': zone,
                'capacity': 1100 if zone == 'Commercial' else 240,
                'current_fill_pct': random.randint(15, 45)
            })
        print(f"{len(self.bins)} Bins mapped to the road network.")

    def auto_place_bins_at_intersections(self, max_bins=50, commercial_bins_per_junction=2,
                                          domestic_bins_per_junction=1, seed=42):
        """
        Places bins across most of the road network's intersections instead of
        a handful of hand-picked points.

        Major junctions (4 or more streets meeting) are treated as likely
        commercial zones, since busy crossroads are where shops, offices, and
        eateries tend to cluster, so they get more bins per junction. Minor
        junctions (exactly 3 streets meeting, i.e. T-junctions) are treated as
        domestic residential zones and get a single bin each.

        max_bins caps the total so the distance matrix / OR-Tools solve stays
        fast; if the network has more candidate junctions than that, a
        proportional random sample is kept.
        """
        random.seed(seed)
        spn = get_streets_per_node(self.G)

        commercial_nodes = [n for n, c in spn.items() if c >= 4 and n != self.depot]
        domestic_nodes = [n for n, c in spn.items() if c == 3 and n != self.depot]

        print(f"Found {len(commercial_nodes)} major junctions and "
              f"{len(domestic_nodes)} minor junctions on the network.", flush=True)

        self.bins = []
        bin_id = 0

        def add_bin(node_id, zone):
            nonlocal bin_id
            self.bins.append({
                'id': bin_id, 'node': node_id,
                'lat': self.G.nodes[node_id]['y'], 'lon': self.G.nodes[node_id]['x'],
                'zone': zone,
                'capacity': 1100 if zone == 'Commercial' else 240,
                'current_fill_pct': random.randint(15, 45)
            })
            bin_id += 1

        for n in commercial_nodes:
            for _ in range(commercial_bins_per_junction):
                add_bin(n, 'Commercial')

        for n in domestic_nodes:
            for _ in range(domestic_bins_per_junction):
                add_bin(n, 'Domestic')

        # Cap total bins for solver performance, keeping the zone proportion intact
        if len(self.bins) > max_bins:
            commercial = [b for b in self.bins if b['zone'] == 'Commercial']
            domestic = [b for b in self.bins if b['zone'] == 'Domestic']
            keep_commercial = max(1, round(max_bins * len(commercial) / len(self.bins)))
            keep_domestic = max_bins - keep_commercial
            sampled = (random.sample(commercial, min(keep_commercial, len(commercial)))
                       + random.sample(domestic, min(keep_domestic, len(domestic))))
            for i, b in enumerate(sampled):
                b['id'] = i
            self.bins = sampled

        n_commercial = sum(1 for b in self.bins if b['zone'] == 'Commercial')
        n_domestic = sum(1 for b in self.bins if b['zone'] == 'Domestic')
        print(f"{len(self.bins)} bins placed ({n_commercial} Commercial, {n_domestic} Domestic).",
              flush=True)

    def run_ml_forecast(self, horizon=2):
        forecasts = []
        for b in self.bins:
            rate = 12 if b['zone'] == 'Commercial' else 5
            predicted = min(100, b['current_fill_pct'] + (rate * horizon))
            color = 'red' if predicted >= 80 else ('orange' if predicted >= 60 else 'green')
            status = 'CRITICAL' if predicted >= 80 else ('WARNING' if predicted >= 60 else 'OPTIMAL')
            forecasts.append({**b, 'pred_fill': round(predicted, 1), 'status': status, 'color': color})
        return forecasts

    def solve_route(self, targets):
        nodes_to_visit = [self.depot] + [t['node'] for t in targets]
        num_locs = len(nodes_to_visit)
        if num_locs < 2:
            return [], 0

        # Build Distance Matrix using standard NetworkX
        matrix = [[int(nx.shortest_path_length(self.G, nodes_to_visit[i], nodes_to_visit[j], weight='length'))
                    for j in range(num_locs)] for i in range(num_locs)]

        manager = pywrapcp.RoutingIndexManager(num_locs, 1, 0)
        routing = pywrapcp.RoutingModel(manager)

        def dist_cb(f, t):
            return matrix[manager.IndexToNode(f)][manager.IndexToNode(t)]

        idx = routing.RegisterTransitCallback(dist_cb)
        routing.SetArcCostEvaluatorOfAllVehicles(idx)
        params = pywrapcp.DefaultRoutingSearchParameters()
        params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC

        solution = routing.SolveWithParameters(params)
        route_nodes, dist = [], 0
        if solution:
            index = routing.Start(0)
            while not routing.IsEnd(index):
                prev = index
                route_nodes.append(nodes_to_visit[manager.IndexToNode(index)])
                index = solution.Value(routing.NextVar(index))
                dist += matrix[manager.IndexToNode(prev)][manager.IndexToNode(index)]
            route_nodes.append(nodes_to_visit[manager.IndexToNode(index)])
        return route_nodes, dist

    def generate_dashboard(self, data, route_nodes, dist_meters, filename, title):
        m = folium.Map(location=self.center, zoom_start=15)
        folium.Marker(self.center, popup="DEPOT", icon=folium.Icon(color='black', icon='home')).add_to(m)
        for b in data:
            icon = 'shopping-cart' if b['zone'] == 'Commercial' else 'home'
            folium.Marker(
                [b['lat'], b['lon']],
                popup=f"Zone: {b['zone']}<br>Cap: {b['capacity']}L<br>Pred: {b.get('pred_fill', b['current_fill_pct'])}%",
                icon=folium.Icon(color=b.get('color', 'blue'), icon=icon, prefix='fa')
            ).add_to(m)

        if route_nodes:
            path_coords = []
            for i in range(len(route_nodes) - 1):
                p = nx.shortest_path(self.G, route_nodes[i], route_nodes[i + 1], weight='length')
                for node in p:
                    path_coords.append([self.G.nodes[node]['y'], self.G.nodes[node]['x']])
            folium.PolyLine(path_coords, color="blue" if "Smart" in title else "red", weight=6).add_to(m)

            km = dist_meters / 1000
            fuel = km / 8
            cost = fuel * self.fuel_price

            info_box = f'''<div style="position: fixed; top: 10px; right: 10px; width: 220px; background:
white; border: 2px solid black; z-index: 9999; padding: 10px; border-radius:
8px;"><b>{title}</b><hr>Dist: {km:.2f} km<br>Cost: Rs {cost:.2f}</div>'''
            m.get_root().html.add_child(folium.Element(info_box))

        m.save(filename)

    def build_report_metrics(self, static_dist, smart_dist, smart_bins_count):
        """Turns the raw route outputs into the metrics dict expected by
        ReportGenerator.generate_docx()."""
        trad_bins = len(self.bins)
        smart_bins = smart_bins_count

        trad_dist = round(static_dist / 1000, 2)
        smart_dist_km = round(smart_dist / 1000, 2)

        trad_fuel = round(trad_dist / 8, 2)
        smart_fuel = round(smart_dist_km / 8, 2)

        trad_cost = trad_fuel * self.fuel_price
        smart_cost = smart_fuel * self.fuel_price

        trad_co2 = round(trad_fuel * self.CO2_PER_LITER, 2)
        smart_co2 = round(smart_fuel * self.CO2_PER_LITER, 2)

        saved_dist = round(trad_dist - smart_dist_km, 2)
        pct_dist_saved = round((saved_dist / trad_dist * 100) if trad_dist else 0, 1)
        saved_fuel = round(trad_fuel - smart_fuel, 2)
        saved_cost = trad_cost - smart_cost
        saved_co2 = round(trad_co2 - smart_co2, 2)

        collection_pct = round((smart_bins / trad_bins * 100) if trad_bins else 0, 1)

        return {
            'trad_bins': trad_bins, 'smart_bins': smart_bins, 'collection_pct': collection_pct,
            'trad_dist': trad_dist, 'smart_dist': smart_dist_km,
            'trad_fuel': trad_fuel, 'smart_fuel': smart_fuel,
            'trad_cost': trad_cost, 'smart_cost': smart_cost,
            'trad_co2': trad_co2, 'smart_co2': smart_co2,
            'saved_dist': saved_dist, 'pct_dist_saved': pct_dist_saved,
            'saved_fuel': saved_fuel, 'saved_cost': saved_cost, 'saved_co2': saved_co2,
        }


# --- EXECUTION ---

def main():
    print(f"Working directory (output files will be saved here): {os.getcwd()}", flush=True)

    vemana_it = (12.9296, 77.6225)
    project = SmartWasteProject(vemana_it)

    # 1. Auto-place bins at most road intersections, split into
    #    Commercial (major junctions, more bins each) and Domestic
    #    (minor T-junctions, one bin each).
    project.auto_place_bins_at_intersections(max_bins=50)

    # 2. Traditional Baseline: visit every bin
    static_route, static_dist = project.solve_route(project.bins)
    project.generate_dashboard(project.bins, static_route, static_dist,
                                "traditional_baseline.html", "Traditional Baseline")
    print("Saved traditional_baseline.html", flush=True)

    # 3. Smart Simulation: only dispatch when enough bins are predicted full
    smart_route, smart_dist, forecasts, targets = [], 0, [], []
    for h in range(1, 7):
        for b in project.bins:
            b['current_fill_pct'] = min(100, b['current_fill_pct'] + random.randint(8, 15))
        forecasts = project.run_ml_forecast(horizon=2)
        targets = [f for f in forecasts if f['status'] in ['CRITICAL', 'WARNING']]
        if len(targets) >= 3 or h == 6:
            smart_route, smart_dist = project.solve_route(targets)
            project.generate_dashboard(forecasts, smart_route, smart_dist,
                                        "smart_city_dispatch.html", "Smart AI Route")
            print("Saved smart_city_dispatch.html", flush=True)
            print(f"Savings: Rs {((static_dist - smart_dist) / 1000 / 8 * 96.50):.2f}", flush=True)
            break

    # 4. Build the DOCX report from the same metrics
    metrics = project.build_report_metrics(static_dist, smart_dist, len(targets))
    report_path = os.path.join(os.getcwd(), "Smart_Waste_Routing_Report.docx")
    ReportGenerator.generate_docx(metrics, report_path)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("\nThe script hit an error before it could finish. Full details below:\n", flush=True)
        traceback.print_exc()
        sys.exit(1)