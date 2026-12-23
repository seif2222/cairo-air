"""Live run: fetch the last days of observations plus the next-day weather
forecast from Open-Meteo (free, no key), then issue today's Arabic advisory.

Usage:  python3 src/run_live.py
"""
import json
import sys
from datetime import datetime

import pandas as pd
import requests

sys.path.insert(0, "src")
from advisory_agent import AdvisoryAgent
from model_io import Forecaster

LAT, LON, TZ = 30.0444, 31.2357, "Africa/Cairo"
AQ_VARS = ["pm2_5", "pm10", "nitrogen_dioxide", "ozone", "sulphur_dioxide",
           "carbon_monoxide", "dust", "aerosol_optical_depth", "european_aqi"]
WX_VARS = ["temperature_2m", "relative_humidity_2m", "dew_point_2m", "surface_pressure",
           "wind_speed_10m", "wind_direction_10m", "precipitation", "cloud_cover"]


def get(url, params):
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    return r.json()["hourly"]


def main():
    aq = get("https://air-quality-api.open-meteo.com/v1/air-quality",
             dict(latitude=LAT, longitude=LON, hourly=",".join(AQ_VARS),
                  past_days=5, forecast_days=2, timezone=TZ))
    wx = get("https://api.open-meteo.com/v1/forecast",
             dict(latitude=LAT, longitude=LON, hourly=",".join(WX_VARS),
                  past_days=5, forecast_days=2, timezone=TZ))
    a = pd.DataFrame(aq); w = pd.DataFrame(wx)
    for f in (a, w):
        f["time"] = pd.to_datetime(f["time"])
    raw = a.set_index("time").join(w.set_index("time"), how="inner").sort_index()
    print(f"live frame: {len(raw)} hours, {raw.index.min()} .. {raw.index.max()}")

    issue = pd.Timestamp(datetime.now()).floor("h")
    out = AdvisoryAgent(Forecaster("models")).run(raw, issue)
    print(json.dumps({k: out[k] for k in ("issue_time", "tier", "forecast")}, ensure_ascii=False, indent=2))
    for audience, text in out["messages"].items():
        print(f"--- {audience} ---\n{text}\n")
    json.dump(out, open("build/live_run.json", "w"), ensure_ascii=False, indent=2, default=str)


if __name__ == "__main__":
    main()
