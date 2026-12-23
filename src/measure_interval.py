"""Coverage of the calibrated 80% interval on the test year, both weather paths."""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from features import load_frame

off_lo, off_hi = -1.984, 0.725
df = load_frame("data/aq.json", "data/weather.json")
y = df["pm2_5"].shift(-24)

rows = {}
for name, path in (("observed", "build/test_predictions.csv"),
                   ("deployed", "build/test_predictions_deployed.csv")):
    p = pd.read_csv(path, index_col=0, parse_dates=True)
    if "yhat" not in p.columns:
        p = p.rename(columns={"pred": "yhat"})
    p["y"] = y.reindex(p.index)
    p = p[p["y"].notna()]
    p["day"] = p.index.normalize()
    g = p.groupby("day").agg(yhat=("yhat", "mean"), y=("y", "mean"))
    inside = ((g["y"] >= g["yhat"] + off_lo) & (g["y"] <= g["yhat"] + off_hi))
    rows[name] = {"days": int(len(g)), "coverage_calibrated": round(float(inside.mean()), 3),
                  "mean_width": round(float(off_hi - off_lo), 2)}
    # the wide hourly band, averaged to a daily figure, for comparison
    band_lo = p.groupby("day")["lo80"].mean()
    band_hi = p.groupby("day")["hi80"].mean()
    inside2 = ((g["y"] >= band_lo) & (g["y"] <= band_hi))
    rows[name]["coverage_hourly_band"] = round(float(inside2.mean()), 3)
    rows[name]["hourly_band_width_mean"] = round(float((band_hi - band_lo).mean()), 1)

print(json.dumps(rows, indent=1))
json.dump(rows, open("build/interval_coverage.json", "w"), indent=1)
