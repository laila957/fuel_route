# Fuel Route Planner API

A Django REST API that plans road trips across the USA, finds the most **cost-effective fuel stops** using the provided OPIS truckstop dataset, and calculates total fuel spend.

---

## Features

| Feature | Detail |
|---|---|
| Geocoding | City/address text → coordinates via ORS |
| Routing | Full driving route via OpenRouteService (free) |
| Real fuel prices | 6,626 US truckstops from the OPIS dataset |
| Fuel optimisation | Cheapest truckstop within each 500-mile window |
| Cost calculation | 10 mpg vehicle, actual per-stop OPIS prices |
| Map link | OpenStreetMap directions URL (browser-ready) |
| API call budget | **3 calls max** (geocode×2 + route×1) |

---

## Quick Start

### 1. Get a free ORS API key

Visit **https://openrouteservice.org** → sign up (free, no credit card) → copy your key.
Free tier: 2,000 requests/day.

### 2. Install

```bash
cd fuel_route
pip install -r requirements.txt
```

### 3. Set environment variable

```bash
# Linux / macOS
export ORS_API_KEY="your_key_here"

# Windows PowerShell
$env:ORS_API_KEY = "your_key_here"
```

### 4. Run

```bash
python manage.py runserver
```

---

## API Reference

### `POST /api/trip/plan/`

**Request:**
```json
{
    "start":  "New York, NY",
    "finish": "Los Angeles, CA"
}
```

**Success response (200):**
```json
{
    "start": {
        "input": "New York, NY",
        "display_name": "New York, New York, United States",
        "lat": 40.7128,
        "lon": -74.006
    },
    "finish": {
        "input": "Los Angeles, CA",
        "display_name": "Los Angeles, California, United States",
        "lat": 34.0522,
        "lon": -118.2437
    },
    "route": {
        "total_miles": 2790.5,
        "total_duration_hours": 40.2,
        "geometry": { "type": "LineString", "coordinates": [...] }
    },
    "fuel_stops": [
        {
            "mile_marker": 454.2,
            "lat": 36.16,
            "lon": -86.78,
            "truckstop_name": "PILOT TRAVEL CENTER #589",
            "address": "I-40, EXIT 235",
            "city": "Nashville",
            "state": "TN",
            "price_per_gallon": 3.024,
            "gallons_purchased": 45.42,
            "stop_fuel_cost": 137.43
        }
    ],
    "fuel_summary": {
        "total_miles": 2790.5,
        "total_gallons": 279.05,
        "total_fuel_cost_usd": 835.20,
        "cost_breakdown_by_leg": [
            {
                "leg": "Mile 0 → 454",
                "miles": 454.2,
                "gallons": 45.42,
                "fuel_state": "NY",
                "price_per_gallon": 3.65,
                "leg_cost_usd": 165.78
            }
        ]
    },
    "map_url": "https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=...",
    "vehicle_assumptions": {
        "max_range_miles": 500,
        "fuel_efficiency_mpg": 10
    },
    "data_source": "OPIS Truckstop Fuel Prices dataset (6,626 US locations)"
}
```

---

## Testing with Postman

1. Method: `POST`
2. URL: `http://127.0.0.1:8000/api/trip/plan/`
3. Header: `Content-Type: application/json`
4. Body (raw JSON):
```json
{"start": "Chicago, IL", "finish": "Dallas, TX"}
```

### Suggested test routes

| Start | Finish | Approx stops |
|---|---|---|
| New York, NY | Los Angeles, CA | 4–5 |
| Chicago, IL | Miami, FL | 2–3 |
| Seattle, WA | Boston, MA | 5–6 |
| Dallas, TX | Denver, CO | 1 |

---

## Architecture

```
POST /api/trip/plan/
        │
        ▼
  TripPlanView (views.py)
        │  validates input + reads ORS_API_KEY
        ▼
  plan_trip() (services.py)
        ├── geocode_location(start)    ← API call 1
        ├── geocode_location(finish)   ← API call 2
        ├── get_route()                ← API call 3  ← only routing call
        ├── polyline_cumulative_distances()
        ├── find_optimal_fuel_stops()  ← 100% local, zero API calls
        │       ├── states_along_segment()   (bbox lookup, O(50))
        │       └── best_stop_in_states()    (OPIS dataset lookup)
        └── calculate_total_fuel_cost()
```

### Fuel optimisation algorithm

1. Start at mile 0 with a full 500-mile tank.
2. Identify the window `[last_fill, last_fill + 500]`.
3. Sample 12 points across that window; resolve each to a US state via bounding-box lookup.
4. From the OPIS dataset, find the **cheapest truckstop** across all states in the window.
5. Place the fuel stop at the window midpoint (representing that truckstop's corridor).
6. Advance `last_fill`; repeat until destination is within range.

### Why only 3 API calls?

| Call | Purpose |
|---|---|
| `ORS /geocode/search` × 2 | Convert city names → coordinates |
| `ORS /v2/directions` × 1 | Get the full route polyline + distance |

State detection and truckstop selection use the embedded OPIS dataset and bounding-box math — no additional API calls needed.

---

## Project structure

```
fuel_route/
├── manage.py
├── requirements.txt
├── README.md
├── fuel_route/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── trip_planner/
    ├── apps.py
    ├── urls.py
    ├── views.py              ← Django view / request handling
    ├── services.py           ← All business logic
    ├── fuel_data.py          ← OPIS data loader + lookup structures
    └── fuel_stops_data.json  ← 6,626 real US truckstops + prices
```
