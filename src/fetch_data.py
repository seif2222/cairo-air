"""Download the two free Open-Meteo feeds used by the project (no key, no account)."""
import json
import os

import requests

LAT, LON, TZ = 30.0444, 31.2357, "Africa/Cairo"
START, END = "2022-08-01", "2026-12-22"
AQ_VARS = ["pm2_5", "pm10", "nitrogen_dioxide", "ozone", "sulphur_dioxide",
           "carbon_monoxide", "dust", "aerosol_optical_depth", "european_aqi",
           "us_aqi", "boundary_layer_height"]
WX_VARS = ["temperature_2m", "relative_humidity_2m", "dew_point_2m", "surface_pressure",
           "wind_speed_10m", "wind_direction_10m", "precipitation", "cloud_cover"]

os.makedirs("data", exist_ok=True)
jobs = [
    ("data/aq.json", "https://air-quality-api.open-meteo.com/v1/air-quality", AQ_VARS),
    ("data/weather.json", "https://archive-api.open-meteo.com/v1/archive", WX_VARS),
]
for path, url, variables in jobs:
    r = requests.get(url, params=dict(latitude=LAT, longitude=LON, start_date=START, end_date=END,
                                      hourly=",".join(variables), timezone=TZ), timeout=120)
    r.raise_for_status()
    payload = r.json()
    json.dump(payload, open(path, "w"))
    print(path, len(payload["hourly"]["time"]), "hours", payload["hourly"]["time"][0], "->",
          payload["hourly"]["time"][-1])
