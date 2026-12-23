"""Run the saved model on a sample of raw Open-Meteo hours.

Usage:  python3 src/run_model_on_sample.py
Reads data/sample_hours.csv (raw hourly columns), predicts PM2.5 24 hours
ahead with the saved ensemble (models/mlp_pm25_24h.pth + GBR), then runs the
Arabic advisory agent for the issue time 2026-12-21 12:00.
"""
import json
import sys

import pandas as pd

sys.path.insert(0, "src")
from advisory_agent import AdvisoryAgent
from model_io import Forecaster

ISSUE = pd.Timestamp("2026-12-21 12:00")


def main():
    raw = pd.read_csv("data/sample_hours.csv", index_col=0, parse_dates=True)
    fx = Forecaster("models")
    preds = fx.predict_frame(raw)
    window = preds[(preds["target_time"] > ISSUE) &
                   (preds["target_time"] <= ISSUE + pd.Timedelta(hours=24))]
    print(f"sample rows: {len(raw)} ({raw.index.min()} .. {raw.index.max()})")
    print(f"forecast hours in window: {len(window)}")
    print(window[["target_time", "yhat", "lo80", "hi80"]].round(1).head(8).to_string(index=False))
    print(f"\n24h mean forecast: {window['yhat'].mean():.1f} ug/m3 "
          f"(80% interval {window['lo80'].mean():.1f}-{window['hi80'].mean():.1f})")

    agent = AdvisoryAgent(fx)
    out = agent.run(raw, ISSUE)
    print(f"\ntier: {out['tier']}\n")
    for audience, text in out["messages"].items():
        print(f"--- {audience} ---\n{text}\n")
    json.dump(out, open("build/sample_run.json", "w"), ensure_ascii=False, indent=2, default=str)


if __name__ == "__main__":
    main()
