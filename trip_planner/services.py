import math
import requests

from .fuel_data import STOPS_BY_STATE, CHEAPEST_BY_STATE, DEFAULT_FUEL_PRICE

VEHICLE_RANGE = 500  # miles
MPG = 10
METERS_PER_MILE = 1609.344
ORS_BASE = "https://api.openrouteservice.org"
NOMINATIM_BASE = "https://nominatim.openstreetmap.org"

# rough bounding boxes per state, good enough for highway routing
STATE_BBOXES = {
    "WA": (45.5, 49.0, -124.7, -116.9), "OR": (41.9, 46.3, -124.6, -116.5),
    "CA": (32.5, 42.0, -124.4, -114.1), "NV": (35.0, 42.0, -120.0, -114.0),
    "ID": (41.9, 49.0, -117.2, -111.0), "MT": (44.3, 49.0, -116.0, -104.0),
    "WY": (40.9, 45.0, -111.1, -104.0), "UT": (37.0, 42.0, -114.1, -109.0),
    "AZ": (31.3, 37.0, -114.8, -109.0), "CO": (36.9, 41.0, -109.1, -102.0),
    "NM": (31.3, 37.0, -109.1, -103.0), "TX": (25.8, 36.5, -106.6, -93.5),
    "OK": (33.6, 37.0, -103.0, -94.4),  "KS": (36.9, 40.0, -102.1, -94.6),
    "NE": (39.9, 43.0, -104.1, -95.3),  "SD": (42.4, 45.9, -104.1, -96.4),
    "ND": (45.9, 49.0, -104.1, -96.6),  "MN": (43.5, 49.4, -97.2, -89.5),
    "IA": (40.3, 43.5, -96.6, -90.1),   "MO": (35.9, 40.6, -95.8, -89.1),
    "AR": (33.0, 36.5, -94.6, -89.6),   "LA": (28.9, 33.0, -94.0, -88.8),
    "MS": (30.1, 35.0, -91.7, -88.1),   "AL": (30.1, 35.0, -88.5, -84.9),
    "TN": (34.9, 36.7, -90.3, -81.6),   "KY": (36.5, 39.1, -89.6, -81.9),
    "IL": (36.9, 42.5, -91.5, -87.0),   "IN": (37.7, 41.8, -88.1, -84.8),
    "OH": (38.4, 42.3, -84.8, -80.5),   "MI": (41.7, 48.3, -90.4, -82.4),
    "WI": (42.5, 47.1, -92.9, -86.8),   "GA": (30.3, 35.0, -85.6, -80.8),
    "FL": (24.4, 31.0, -87.6, -80.0),   "SC": (32.0, 35.2, -83.4, -78.5),
    "NC": (33.8, 36.6, -84.3, -75.5),   "VA": (36.5, 39.5, -83.7, -75.2),
    "WV": (37.2, 40.6, -82.7, -77.7),   "PA": (39.7, 42.3, -80.5, -74.7),
    "NY": (40.5, 45.0, -79.8, -71.9),   "VT": (42.7, 45.0, -73.4, -71.5),
    "NH": (42.7, 45.3, -72.6, -70.6),   "ME": (43.0, 47.5, -71.1, -66.9),
    "MA": (41.2, 42.9, -73.5, -69.9),   "RI": (41.1, 42.0, -71.9, -71.1),
    "CT": (40.9, 42.1, -73.7, -71.8),   "NJ": (38.9, 41.4, -75.6, -73.9),
    "DE": (38.4, 39.8, -75.8, -75.0),   "MD": (37.9, 39.7, -79.5, -75.0),
    "DC": (38.8, 38.9, -77.1, -76.9),
}


def get_state(lon, lat):
    matches = [
        s for s, (min_lat, max_lat, min_lon, max_lon) in STATE_BBOXES.items()
        if min_lat <= lat <= max_lat and min_lon <= lon <= max_lon
    ]
    if not matches:
        # shouldn't happen for US routes but just in case
        return "TX"
    if len(matches) == 1:
        return matches[0]
    # borders overlap, pick closest centre
    def dist_to_centre(s):
        b = STATE_BBOXES[s]
        return ((b[0]+b[1])/2 - lat)**2 + ((b[2]+b[3])/2 - lon)**2
    return min(matches, key=dist_to_centre)


def geocode(location):
    """Geocode using Nominatim (OSM) — free, no API key, US only."""
    resp = requests.get(
        f"{NOMINATIM_BASE}/search",
        params={"q": location, "countrycodes": "us", "format": "json", "limit": 1},
        headers={"User-Agent": "FuelRouteApp/1.0"},
        timeout=10,
    )
    resp.raise_for_status()
    results = resp.json()
    if not results:
        raise ValueError(f"Couldn't find '{location}' in the US")
    r = results[0]
    lat, lon = float(r["lat"]), float(r["lon"])
    state = get_state(lon, lat)
    return {
        "lat": lat, "lon": lon,
        "display_name": r.get("display_name", location),
        "state": state,
    }


def get_route(start, finish, api_key):
    resp = requests.post(
        f"{ORS_BASE}/v2/directions/driving-car/geojson",
        headers={"Authorization": api_key, "Content-Type": "application/json"},
        json={
            "coordinates": [[start["lon"], start["lat"]], [finish["lon"], finish["lat"]]],
            "instructions": False,
        },
        timeout=30
    )
    resp.raise_for_status()
    features = resp.json().get("features", [])
    if not features:
        raise ValueError("No route found between those locations")
    return features[0]


def haversine(lat1, lon1, lat2, lon2):
    R = 3958.8
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))


def build_cumulative_distances(coords):
    distances = [0.0]
    for i in range(1, len(coords)):
        lon1, lat1 = coords[i-1]
        lon2, lat2 = coords[i]
        distances.append(distances[-1] + haversine(lat1, lon1, lat2, lon2))
    return distances


def point_at_mile(coords, cum_distances, target_mile):
    if target_mile <= 0:
        return coords[0]
    if target_mile >= cum_distances[-1]:
        return coords[-1]
    for i in range(1, len(cum_distances)):
        if cum_distances[i] >= target_mile:
            seg_len = cum_distances[i] - cum_distances[i-1]
            t = (target_mile - cum_distances[i-1]) / seg_len if seg_len > 0 else 0
            lon = coords[i-1][0] + t * (coords[i][0] - coords[i-1][0])
            lat = coords[i-1][1] + t * (coords[i][1] - coords[i-1][1])
            return [lon, lat]
    return coords[-1]


def find_fuel_stops(coords, cum_distances, total_miles):
    stops = []
    last_fillup = 0.0

    while last_fillup + VEHICLE_RANGE < total_miles:
        window_end = min(last_fillup + VEHICLE_RANGE, total_miles)

        # figure out what states we pass through in this window
        states_seen = []
        for i in range(12):
            mile = last_fillup + (window_end - last_fillup) * (i+1) / 13
            pt = point_at_mile(coords, cum_distances, mile)
            state = get_state(pt[0], pt[1])
            if state not in states_seen:
                states_seen.append(state)

        # find cheapest truckstop across those states
        best_stop = None
        for state in states_seen:
            state_stops = STOPS_BY_STATE.get(state, [])
            if state_stops:
                candidate = state_stops[0]  # already sorted by price
                if best_stop is None or candidate["price"] < best_stop["price"]:
                    best_stop = candidate

        stop_mile = window_end
        pt = point_at_mile(coords, cum_distances, stop_mile)
        miles_this_leg = stop_mile - last_fillup
        gallons = miles_this_leg / MPG

        if best_stop:
            stops.append({
                "mile_marker": round(stop_mile, 1),
                "lat": round(pt[1], 6),
                "lon": round(pt[0], 6),
                "truckstop_name": best_stop["name"],
                "address": best_stop["address"],
                "city": best_stop["city"],
                "state": best_stop["state"],
                "price_per_gallon": best_stop["price"],
                "gallons_purchased": round(gallons, 2),
                "stop_fuel_cost": round(gallons * best_stop["price"], 2),
            })
        else:
            # fallback if no stop found (shouldn't really happen)
            state = get_state(pt[0], pt[1])
            price = CHEAPEST_BY_STATE.get(state, DEFAULT_FUEL_PRICE)
            stops.append({
                "mile_marker": round(stop_mile, 1),
                "lat": round(pt[1], 6),
                "lon": round(pt[0], 6),
                "truckstop_name": "Unknown",
                "address": "", "city": "", "state": state,
                "price_per_gallon": price,
                "gallons_purchased": round(gallons, 2),
                "stop_fuel_cost": round(gallons * price, 2),
            })

        last_fillup = stop_mile

    return stops


def calc_total_cost(total_miles, stops, start_state):
    # work out cost leg by leg - each leg uses the price from where we fueled up
    all_waypoints = (
        [{"mile_marker": 0.0, "state": start_state,
          "price_per_gallon": CHEAPEST_BY_STATE.get(start_state, DEFAULT_FUEL_PRICE)}]
        + stops
        + [{"mile_marker": total_miles}]
    )

    total = 0.0
    cost_breakdown_by_leg = []
    for i in range(len(all_waypoints) - 1):
        src = all_waypoints[i]
        dst = all_waypoints[i+1]
        miles = dst["mile_marker"] - src["mile_marker"]
        gallons = miles / MPG
        price = src["price_per_gallon"]
        cost = gallons * price
        total += cost
        cost_breakdown_by_leg.append({
            "leg": f"Mile {src['mile_marker']:.0f} → {dst['mile_marker']:.0f}",
            "miles": round(miles, 1),
            "gallons": round(gallons, 2),
            "fuel_state": src.get("state", start_state),
            "price_per_gallon": price,
            "leg_cost_usd": round(cost, 2),
        })

    return {
        "total_miles": round(total_miles, 1),
        "total_gallons": round(total_miles / MPG, 2),
        "total_fuel_cost_usd": round(total, 2),
        "cost_breakdown_by_leg": cost_breakdown_by_leg,
    }


def plan_trip(start_input, finish_input, api_key):
    start = geocode(start_input)
    finish = geocode(finish_input)

    route = get_route(start, finish, api_key)
    coords = route["geometry"]["coordinates"]
    summary = route["properties"]["summary"]

    total_miles = summary["distance"] / METERS_PER_MILE
    cum_distances = build_cumulative_distances(coords)

    stops = find_fuel_stops(coords, cum_distances, total_miles)
    cost_summary = calc_total_cost(total_miles, stops, start["state"])

    all_points = (
        [f"{start['lat']},{start['lon']}"]
        + [f"{s['lat']},{s['lon']}" for s in stops]
        + [f"{finish['lat']},{finish['lon']}"]
    )
    map_url = "https://www.google.com/maps/dir/" + "/".join(all_points)

    return {
        "start": {
            "input": start_input,
            "display_name": start["display_name"],
            "lat": start["lat"],
            "lon": start["lon"],
        },
        "finish": {
            "input": finish_input,
            "display_name": finish["display_name"],
            "lat": finish["lat"],
            "lon": finish["lon"],
        },
        "route": {
            "total_miles": round(total_miles, 1),
            "total_duration_hours": round(summary["duration"] / 3600, 2),
            "geometry": route["geometry"],
        },
        "fuel_stops": stops,
        "fuel_summary": cost_summary,
        "map_url": map_url,
        "vehicle_assumptions": {
            "max_range_miles": VEHICLE_RANGE,
            "fuel_efficiency_mpg": MPG,
        },
        "data_source": "OPIS Truckstop Fuel Prices dataset (6,626 US locations)",
    }
