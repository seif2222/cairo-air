"""Model experiments: baselines, linear, gradient boosting, MLP, ensemble.

Everything is time-ordered. Model selection uses VAL only; TEST is read once
at the end for the numbers that go into the documentation.
"""
import json
import sys

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, "src")
from features import HORIZON, build_features, load_frame

WX_FUTURE = ["temperature_2m", "relative_humidity_2m", "dew_point_2m",
             "surface_pressure", "wind_speed_10m", "precipitation", "cloud_cover"]
RNG = 0
torch.manual_seed(RNG)
np.random.seed(RNG)


def add_future_weather(df, X):
    """Variant B: weather at t+24 from the (free) forecast API would be used in
    production; here we use observed weather as a perfect-forecast proxy."""
    Xb = X.copy()
    rad = np.deg2rad(df["wind_direction_10m"])
    Xb["fut_temp"] = df["temperature_2m"].shift(-HORIZON)
    Xb["fut_rh"] = df["relative_humidity_2m"].shift(-HORIZON)
    Xb["fut_press"] = df["surface_pressure"].shift(-HORIZON)
    Xb["fut_precip"] = df["precipitation"].shift(-HORIZON)
    Xb["fut_cloud"] = df["cloud_cover"].shift(-HORIZON)
    Xb["fut_wind_u"] = (-df["wind_speed_10m"] * np.cos(rad)).shift(-HORIZON)
    Xb["fut_wind_v"] = (-df["wind_speed_10m"] * np.sin(rad)).shift(-HORIZON)
    Xb["fut_wind_speed"] = df["wind_speed_10m"].shift(-HORIZON)
    return Xb


class MLP(nn.Module):
    def __init__(self, n_in):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_in, 128), nn.ReLU(), nn.Dropout(0.15),
            nn.Linear(128, 64), nn.ReLU(), nn.Dropout(0.10),
            nn.Linear(64, 1),
        )

    def forward(self, x):
        return self.net(x).squeeze(-1)


def fit_mlp(Xtr, ytr, Xva, yva, epochs=120, bs=256, lr=1e-3):
    sc = StandardScaler().fit(Xtr)
    Xtr_t = torch.tensor(sc.transform(Xtr), dtype=torch.float32)
    ytr_t = torch.tensor(ytr, dtype=torch.float32)
    Xva_t = torch.tensor(sc.transform(Xva), dtype=torch.float32)
    yva_t = torch.tensor(yva, dtype=torch.float32)
    model = MLP(Xtr.shape[1])
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    loss_fn = nn.HuberLoss(delta=1.0)
    best, best_state, wait = np.inf, None, 0
    n = len(Xtr_t)
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(n)
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            opt.zero_grad()
            loss = loss_fn(model(Xtr_t[idx]), ytr_t[idx])
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            v = loss_fn(model(Xva_t), yva_t).item()
        if v < best - 1e-4:
            best, best_state, wait = v, {k: t.clone() for k, t in model.state_dict().items()}, 0
        else:
            wait += 1
            if wait >= 12:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model, sc, best, ep + 1


def metrics(name, pred, true):
    mae = mean_absolute_error(true, pred)
    return dict(model=name, MAE=round(mae, 2), RMSE=round(mean_squared_error(true, pred) ** 0.5, 2),
                R2=round(r2_score(true, pred), 3), bias=round(float(np.mean(pred - true)), 2))


def alert_metrics(daily, th):
    obs = daily["obs"] >= th
    out = {}
    for m in [c for c in daily.columns if c.startswith("pred_")]:
        pred = daily[m] >= th
        tp = int((pred & obs).sum()); fp = int((pred & ~obs).sum()); fn = int((~pred & obs).sum())
        prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
        out[m.replace("pred_", "")] = dict(precision=round(prec, 2), recall=round(rec, 2),
                                           f1=round(2 * prec * rec / max(prec + rec, 1e-9), 2),
                                           tp=tp, fp=fp, fn=fn)
    return out


def main():
    df = load_frame("data/aq.json", "data/weather.json")
    X = build_features(df)
    Xb = add_future_weather(df, X)
    y = df["pm2_5"].shift(-HORIZON).rename("y")
    d = pd.concat([Xb, y, df["pm2_5"].rename("pm_now")], axis=1).dropna()
    print("rows", len(d), d.index.min(), "->", d.index.max())

    tr = d[d.index < "2025-07-01"]
    va = d[(d.index >= "2025-07-01") & (d.index < "2026-01-01")]
    te = d[d.index >= "2026-01-01"]
    feats_a = [c for c in X.columns]
    feats_b = [c for c in Xb.columns]
    print("sizes", len(tr), len(va), len(te))

    print("\nseasonal daily-mean share above thresholds (train/val/test):")
    for nm, s in (("train", tr), ("val", va), ("test", te)):
        dm = s["y"].resample("D").mean()
        print(f"  {nm}: days={len(dm)} >15={100*(dm>=15).mean():.0f}% >25={100*(dm>=25).mean():.0f}% "
              f">50={100*(dm>=50).mean():.0f}% max={dm.max():.0f}")

    clim = tr.groupby([tr.index.month, tr.index.hour])["y"].mean()

    def run(split_name, s, fit_frame):
        print(f"\n=== {split_name} ===")
        rows = [metrics("persistence", s["pm_now"].values, s["y"].values)]
        p_clim = pd.Series(list(zip(s.index.month, s.index.hour)), index=s.index).map(clim).values
        rows.append(metrics("climatology", p_clim, s["y"].values))

        ridge = Ridge(alpha=3.0).fit(fit_frame[feats_a], fit_frame["y"])
        p_ridge = ridge.predict(s[feats_a])
        rows.append(metrics("ridge", p_ridge, s["y"].values))

        ridge_log = Ridge(alpha=3.0).fit(fit_frame[feats_a], np.log(fit_frame["y"]))
        p_ridge_log = np.exp(ridge_log.predict(s[feats_a]))
        rows.append(metrics("ridge-log", p_ridge_log, s["y"].values))

        gbr = HistGradientBoostingRegressor(max_iter=800, learning_rate=0.05, max_leaf_nodes=31,
                                            min_samples_leaf=20, l2_regularization=1.0,
                                            early_stopping=True, validation_fraction=0.12,
                                            random_state=RNG)
        gbr.fit(fit_frame[feats_a], fit_frame["y"])
        p_gbr = gbr.predict(s[feats_a])
        rows.append(metrics("gbr", p_gbr, s["y"].values))

        gbr_log = HistGradientBoostingRegressor(max_iter=800, learning_rate=0.05, max_leaf_nodes=31,
                                                min_samples_leaf=20, l2_regularization=1.0,
                                                early_stopping=True, validation_fraction=0.12,
                                                random_state=RNG)
        gbr_log.fit(fit_frame[feats_a], np.log(fit_frame["y"]))
        p_gbr_log = np.exp(gbr_log.predict(s[feats_a]))
        rows.append(metrics("gbr-log", p_gbr_log, s["y"].values))

        gbr_b = HistGradientBoostingRegressor(max_iter=800, learning_rate=0.05, max_leaf_nodes=31,
                                              min_samples_leaf=20, l2_regularization=1.0,
                                              early_stopping=True, validation_fraction=0.12,
                                              random_state=RNG)
        gbr_b.fit(fit_frame[feats_b], fit_frame["y"])
        p_gbrb = gbr_b.predict(s[feats_b])
        rows.append(metrics("gbr+futureWx", p_gbrb, s["y"].values))

        ens = 0.5 * p_ridge + 0.5 * p_gbrb
        rows.append(metrics("ens(ridge,gbrb)", ens, s["y"].values))
        ens2 = 0.5 * p_gbr + 0.5 * p_gbrb
        rows.append(metrics("ens(gbr,gbrb)", ens2, s["y"].values))
        print(pd.DataFrame(rows).to_string(index=False))

        daily = pd.DataFrame({"obs": s["y"], "pred_pers": s["pm_now"], "pred_ridge": p_ridge,
                              "pred_gbr": p_gbr, "pred_gbrb": p_gbrb, "pred_ens2": ens2}).resample("D").mean().dropna()
        for th in (25, 50):
            print(f"  alerts @{th}:", json.dumps(alert_metrics(daily, th)))
        return rows

    run("VAL", va, tr)
    run("TEST", te, pd.concat([tr, va]))


if __name__ == "__main__":
    main()
