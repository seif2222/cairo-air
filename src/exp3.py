"""Does a 14/30-day rolling 'regime' feature help? Decided on walk-forward CV only."""
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score

sys.path.insert(0, "src")
from features import HORIZON, build_features, load_frame

df = load_frame("data/aq.json", "data/weather.json")
X = build_features(df)
rad = np.deg2rad(df["wind_direction_10m"])
X["fut_temp"] = df["temperature_2m"].shift(-HORIZON)
X["fut_rh"] = df["relative_humidity_2m"].shift(-HORIZON)
X["fut_dew"] = df["dew_point_2m"].shift(-HORIZON)
X["fut_press"] = df["surface_pressure"].shift(-HORIZON)
X["fut_precip"] = df["precipitation"].shift(-HORIZON)
X["fut_cloud"] = df["cloud_cover"].shift(-HORIZON)
X["fut_wind_speed"] = df["wind_speed_10m"].shift(-HORIZON)
X["fut_wind_u"] = (-df["wind_speed_10m"] * np.cos(rad)).shift(-HORIZON)
X["fut_wind_v"] = (-df["wind_speed_10m"] * np.sin(rad)).shift(-HORIZON)
base = list(X.columns)

X["pm25_roll336"] = df["pm2_5"].rolling(336).mean()
X["pm25_roll720"] = df["pm2_5"].rolling(720).mean()
X["dust_roll336"] = df["dust"].rolling(336).mean()
X["pm10_roll336"] = df["pm10"].rolling(336).mean()
X["pm25_vs_30d"] = df["pm2_5"] - df["pm2_5"].rolling(720).mean()
X["blh_like_press_trend"] = df["surface_pressure"].rolling(72).mean() - df["surface_pressure"].rolling(720).mean()
ext = base + ["pm25_roll336", "pm25_roll720", "dust_roll336", "pm10_roll336", "pm25_vs_30d",
              "blh_like_press_trend"]

y = df["pm2_5"].shift(-HORIZON).rename("y")
d = pd.concat([X, y], axis=1).dropna()
print("rows", len(d))

folds = [("2024-01-01", "2024-07-01"), ("2024-07-01", "2025-01-01"),
         ("2025-01-01", "2025-07-01"), ("2025-07-01", "2026-01-01")]


def gbr():
    return HistGradientBoostingRegressor(max_iter=800, learning_rate=0.05, max_leaf_nodes=31,
                                         min_samples_leaf=20, l2_regularization=1.0,
                                         early_stopping=True, validation_fraction=0.12, random_state=0)


for name, feats in (("base", base), ("+regime", ext)):
    maes, r2s = [], []
    for a, b in folds:
        tr = d[d.index < a]; te = d[(d.index >= a) & (d.index < b)]
        g = gbr().fit(tr[feats], tr["y"])
        p = g.predict(te[feats])
        maes.append(mean_absolute_error(te["y"], p)); r2s.append(r2_score(te["y"], p))
    print(f"{name:8s} CV MAE {np.mean(maes):.2f} (+-{np.std(maes):.2f})  R2 {np.mean(r2s):.3f}  folds {np.round(maes,2)}")

# also check the 2026 test as an out-of-sample check (not used for the decision)
tr = d[d.index < "2026-01-01"]; te = d[d.index >= "2026-01-01"]
for name, feats in (("base", base), ("+regime", ext)):
    g = gbr().fit(tr[feats], tr["y"])
    p = g.predict(te[feats])
    print(f"{name:8s} test MAE {mean_absolute_error(te['y'], p):.2f} R2 {r2_score(te['y'], p):.3f}")
