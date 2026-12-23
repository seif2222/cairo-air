"""How much does the deployed path lose by using the weather forecast instead
of observed weather?

The shipped test metrics were produced with observed future weather (a perfect
forecast). The deployed system feeds the model Open-Meteo's forecast. This
script rebuilds the nine fut_* columns from archived 24-hour-lead forecasts
(the previous-runs API, variable *_previous_day1 at valid time t+24) and
recomputes the same test-year metrics side by side.
"""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from features import build_features, load_frame
from model_io import Forecaster, add_future_weather

TEST_START, TEST_END = "2026-01-01", "2026-12-21"

df = load_frame("data/aq.json", "data/weather.json")
fx = Forecaster("models")
X_obs = add_future_weather(df, build_features(df))[fx.features]

prev = pd.DataFrame(json.load(open("data/prev_runs_2026.json"))["hourly"])
prev["time"] = pd.to_datetime(prev["time"])
prev = prev.set_index("time").astype(float).reindex(df.index)

X_fc = X_obs.copy()
spd = prev["wind_speed_10m_previous_day1"]
rad = np.deg2rad(prev["wind_direction_10m_previous_day1"])
X_fc["fut_temp"] = prev["temperature_2m_previous_day1"].shift(-24)
X_fc["fut_rh"] = prev["relative_humidity_2m_previous_day1"].shift(-24)
X_fc["fut_dew"] = prev["dew_point_2m_previous_day1"].shift(-24)
X_fc["fut_press"] = prev["surface_pressure_previous_day1"].shift(-24)
X_fc["fut_precip"] = prev["precipitation_previous_day1"].shift(-24)
X_fc["fut_cloud"] = prev["cloud_cover_previous_day1"].shift(-24)
X_fc["fut_wind_speed"] = spd.shift(-24)
X_fc["fut_wind_u"] = (-spd * np.cos(rad)).shift(-24)
X_fc["fut_wind_v"] = (-spd * np.sin(rad)).shift(-24)

y = df["pm2_5"].shift(-24)


def per_model(X, name):
    ok = X.notna().all(axis=1) & y.notna()
    idx = X.index[ok]
    idx = idx[(idx >= TEST_START) & (idx <= TEST_END)]
    p = fx.predict_features(X.loc[idx])
    t = y.loc[idx]
    out = {}
    for col, label in (("yhat", "ensemble"), ("yhat_gbr", "gbr"), ("yhat_mlp", "mlp")):
        err = p[col] - t
        out[label] = {"MAE": round(float(err.abs().mean()), 2),
                      "RMSE": round(float(np.sqrt((err ** 2).mean())), 2),
                      "R2": round(float(1 - (err ** 2).sum() / ((t - t.mean()) ** 2).sum()), 3),
                      "bias": round(float(err.mean()), 2)}
    out["rows"] = int(len(idx))
    out["path"] = name
    return out


def score(X, name):
    ok = X.notna().all(axis=1) & y.notna()
    idx = X.index[ok]
    idx = idx[(idx >= TEST_START) & (idx <= TEST_END)]
    p = fx.predict_features(X.loc[idx])
    t = y.loc[idx]
    err = p["yhat"] - t
    out = {
        "model": name,
        "rows": int(len(idx)),
        "mae": round(float(err.abs().mean()), 3),
        "rmse": round(float(np.sqrt((err ** 2).mean())), 3),
        "r2": round(float(1 - (err ** 2).sum() / ((t - t.mean()) ** 2).sum()), 4),
        "bias": round(float(err.mean()), 3),
    }
    # daily means
    d = pd.DataFrame({"yhat": p["yhat"], "y": t})
    d["day"] = d.index.normalize()
    g = d.groupby("day").agg(yhat=("yhat", "mean"), y=("y", "mean"))
    de = g["yhat"] - g["y"]
    out["daily_mae"] = round(float(de.abs().mean()), 3)
    out["daily_r2"] = round(float(1 - (de ** 2).sum() / ((g["y"] - g["y"].mean()) ** 2).sum()), 4)
    out["days"] = int(len(g))
    # tiers on the daily mean, CairoAir bands
    def tier(v):
        return 0 if v < 15 else 1 if v < 25 else 2 if v < 50 else 3
    out["tier_acc"] = round(float((g["yhat"].map(tier) == g["y"].map(tier)).mean()), 4)
    # alerts at 25 and 50 on the daily mean
    for thr in (25, 50):
        for label, series in (("central", g["yhat"]), ("central+4", g["yhat"] + 4)):
            warn = series >= thr
            truth = g["y"] >= thr
            tp = int((warn & truth).sum()); fp = int((warn & ~truth).sum()); fn = int((~warn & truth).sum())
            prec = tp / (tp + fp) if tp + fp else 0.0
            rec = tp / (tp + fn) if tp + fn else 0.0
            out[f"alert{thr}_{label}"] = {"precision": round(prec, 3), "recall": round(rec, 3),
                                          "f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0,
                                          "positives": int(truth.sum())}
    return out, p, g


obs, p_obs, g_obs = score(X_obs, "observed weather (shipped)")
fc, p_fc, g_fc = score(X_fc, "24h-lead weather forecast (deployed)")

print(json.dumps(obs, indent=1))
print(json.dumps(fc, indent=1))
print("\nMAE delta: %.2f -> %.2f  (+%.0f%%)" % (obs["mae"], fc["mae"], 100 * (fc["mae"] / obs["mae"] - 1)))

json.dump({"observed": obs, "forecast": fc,
           "models_observed": per_model(X_obs, "observed"),
           "models_deployed": per_model(X_fc, "deployed")},
          open("build/weather_gap.json", "w"), indent=1)

# persist the deployed-path predictions for later use (interval calibration check)
p_fc.to_csv("build/test_predictions_deployed.csv")
print("wrote build/weather_gap.json and build/test_predictions_deployed.csv")
