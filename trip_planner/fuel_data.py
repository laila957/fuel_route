import json
import os

_here = os.path.dirname(__file__)

with open(os.path.join(_here, "fuel_stops_data.json")) as f:
    ALL_STOPS = json.load(f)

# group by state and sort cheapest first - we'll just grab index 0 when we need the best price
STOPS_BY_STATE = {}
for stop in ALL_STOPS:
    STOPS_BY_STATE.setdefault(stop["state"], []).append(stop)

for state in STOPS_BY_STATE:
    STOPS_BY_STATE[state].sort(key=lambda s: s["price"])

CHEAPEST_BY_STATE = {state: stops[0]["price"] for state, stops in STOPS_BY_STATE.items()}

DEFAULT_FUEL_PRICE = 3.30
