"""Data audit: provenance numbers and cleaning report used in the documentation."""
import json
import sys

import pandas as pd

sys.path.insert(0, "src")
from features import POLL_VARS, WX_VARS, build_features, load_frame

raw_aq = pd.read_json("data/aq.json")
aq = pd.DataFrame(json.load(open("data/aq.json"))["hourly"])
wx = pd.DataFrame(json.load(open("data/weather.json"))["hourly"])
aq["time"] = pd.to_datetime(aq["time"]); wx["time"] = pd.to_datetime(wx["time"])

out = {"aq_hours": len(aq), "wx_hours": len(wx),
       "aq_range": [str(aq["time"].min()), str(aq["time"].max())],
       "wx_range": [str(wx["time"].min()), str(wx["time"].max())],
       "aq_missing": {c: int(aq[c].isna().sum()) for c in aq.columns if c != "time"},
       "wx_missing": {c: int(wx[c].isna().sum()) for c in wx.columns if c != "time"},
       "duplicate_timestamps": int(aq["time"].duplicated().sum() + wx["time"].duplicated().sum()),
       "time_step_hours": sorted(set(aq["time"].diff().dropna().dt.total_seconds().div(3600).unique().tolist()))}

df = load_frame("data/aq.json", "data/weather.json")
X = build_features(df)
y = df["pm2_5"].shift(-24)
d = pd.concat([X, y.rename("y")], axis=1).dropna()
out["merged_hours"] = int(len(df))
out["modelling_hours"] = int(len(d))
out["modelling_range"] = [str(d.index.min()), str(d.index.max())]
out["dropped_hours"] = int(len(df) - len(d))
out["pm25"] = {k: round(float(v), 2) for k, v in df["pm2_5"].describe().to_dict().items()}
out["pm10"] = {k: round(float(v), 2) for k, v in df["pm10"].describe().to_dict().items()}
out["dust"] = {k: round(float(v), 2) for k, v in df["dust"].describe().to_dict().items()}
out["pm25_above"] = {str(t): round(float((df["pm2_5"] >= t).mean()) * 100, 1) for t in (15, 25, 50, 75)}
out["train_hours"] = int((d.index < "2026-01-01").sum())
out["test_hours"] = int((d.index >= "2026-01-01").sum())
out["feature_count"] = int(len(X.columns))
json.dump(out, open("build/data_audit.json", "w"), indent=2)
print(json.dumps(out, indent=2))
