from __future__ import annotations

import math
from typing import Iterable


EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def nearest_neighbour_route(
    depot: tuple[float, float],
    bins: Iterable[dict],
) -> tuple[list[dict], float]:
    """Fast priority-aware heuristic route. It is not claimed to be globally optimal."""
    remaining = list(bins)
    route: list[dict] = []
    current = depot
    distance = 0.0

    while remaining:
        next_bin = min(
            remaining,
            key=lambda item: (
                haversine_km(current[0], current[1], item["latitude"], item["longitude"])
                * (0.65 if item["fill_percentage"] >= 80 else 1.0)
            ),
        )
        leg = haversine_km(
            current[0], current[1],
            next_bin["latitude"], next_bin["longitude"],
        )
        distance += leg
        route.append(next_bin)
        current = (next_bin["latitude"], next_bin["longitude"])
        remaining.remove(next_bin)

    distance += haversine_km(current[0], current[1], depot[0], depot[1])
    return route, round(distance, 2)


def route_metrics(distance_km: float, fuel_economy_km_l: float = 8.0,
                  fuel_price_per_liter: float = 96.5,
                  co2_per_liter: float = 2.68,
                  average_speed_kmh: float = 25.0) -> dict:
    fuel = distance_km / fuel_economy_km_l
    cost = fuel * fuel_price_per_liter
    co2 = fuel * co2_per_liter
    return {
        "distance_km": round(distance_km, 2),
        "estimated_time_minutes": round(distance_km / average_speed_kmh * 60, 1),
        "fuel_liters": round(fuel, 2),
        "cost": round(cost, 2),
        "co2_kg": round(co2, 2),
    }
