"""Training pipeline for the Cairo 24-hour PM2.5 forecast.

Stages (run separately so each fits a bash call):
  python3 src/train.py cv       walk-forward model comparison  -> build/cv_metrics.csv
  python3 src/train.py select   calibrate on 2025-H2, tune alert margin -> build/selection.json
  python3 src/train.py final    retrain on all data before 2026, evaluate once on 2026
"""
import json
import os
import sys

import joblib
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

RNG = 0
OUT = "build"
MODELS = "models"
TEST_START = "2026-01-01"
VAL_START, VAL_END = "2025-07-01", "2026-01-01"
THRESHOLDS = [15, 25, 50]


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


def fit_mlp(Xtr, ytr, Xva, yva, epochs=90, bs=256, lr=1e-3, seed=RNG):
    torch.manual_seed(seed)
    sc = StandardScaler().fit(Xtr)
    xt = torch.tensor(sc.transform(Xtr), dtype=torch.float32)
    yt = torch.tensor(np.asarray(ytr, dtype=np.float32))
    xv = torch.tensor(sc.transform(Xva), dtype=torch.float32)
    yv = torch.tensor(np.asarray(yva, dtype=np.float32))
    model = MLP(Xtr.shape[1])
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    loss_fn = nn.HuberLoss(delta=1.0)
    best, best_state, wait = np.inf, None, 0
    n = len(xt)
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(n)
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            opt.zero_grad()
            loss_fn(model(xt[idx]), yt[idx]).backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            v = float(loss_fn(model(xv), yv))
        if v < best - 1e-4:
            best, best_state, wait = v, {k: t.clone() for k, t in model.state_dict().items()}, 0
        else:
            wait += 1
            if wait >= 10:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model, sc, best, ep + 1


def gbr(**kw):
    params = dict(max_iter=800, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=20,
                  l2_regularization=1.0, early_stopping=True, validation_fraction=0.12,
                  random_state=RNG)
    params.update(kw)
    return HistGradientBoostingRegressor(**params)


def load_all():
    df = load_frame("data/aq.json", "data/weather.json")
    X = build_features(df)
    rad = np.deg2rad(df["wind_direction_10m"])
    # next-day weather: in production this comes from Open-Meteo's free forecast API
    X["fut_temp"] = df["temperature_2m"].shift(-HORIZON)
    X["fut_rh"] = df["relative_humidity_2m"].shift(-HORIZON)
    X["fut_dew"] = df["dew_point_2m"].shift(-HORIZON)
    X["fut_press"] = df["surface_pressure"].shift(-HORIZON)
    X["fut_precip"] = df["precipitation"].shift(-HORIZON)
    X["fut_cloud"] = df["cloud_cover"].shift(-HORIZON)
    X["fut_wind_speed"] = df["wind_speed_10m"].shift(-HORIZON)
    X["fut_wind_u"] = (-df["wind_speed_10m"] * np.cos(rad)).shift(-HORIZON)
    X["fut_wind_v"] = (-df["wind_speed_10m"] * np.sin(rad)).shift(-HORIZON)
    y = df["pm2_5"].shift(-HORIZON).rename("y")
    d = pd.concat([X, y, df["pm2_5"].rename("pm_now"), df["pm10"].rename("pm10_now"),
                   df["dust"].rename("dust_now")], axis=1).dropna()
    return d, list(X.columns)


def evaluate(pred, true):
    return dict(MAE=round(float(mean_absolute_error(true, pred)), 2),
                RMSE=round(float(mean_squared_error(true, pred) ** 0.5), 2),
                R2=round(float(r2_score(true, pred)), 3),
                bias=round(float(np.mean(np.asarray(pred) - np.asarray(true))), 2))


def stage_cv(d, feats):
    folds = [("2024-01-01", "2024-07-01"), ("2024-07-01", "2025-01-01"),
             ("2025-01-01", "2025-07-01"), ("2025-07-01", "2026-01-01")]
    rows = []
    for i, (a, b) in enumerate(folds):
        tr = d[d.index < a]; te = d[(d.index >= a) & (d.index < b)]
        clim = tr.groupby([tr.index.month, tr.index.hour])["y"].mean()
        p_clim = pd.Series(list(zip(te.index.month, te.index.hour)), index=te.index).map(clim).values
        r = Ridge(alpha=3.0).fit(tr[feats], tr["y"])
        g = gbr().fit(tr[feats], tr["y"])
        m, sc, _, eps = fit_mlp(tr[feats].values, tr["y"].values, te[feats].values, te["y"].values)
        with torch.no_grad():
            p_mlp = m(torch.tensor(sc.transform(te[feats].values), dtype=torch.float32)).numpy()
        p_gbr = g.predict(te[feats]); p_ridge = r.predict(te[feats])
        preds = {
            "persistence": te["pm_now"].values,
            "climatology": p_clim,
            "ridge": p_ridge,
            "gbr": p_gbr,
            "mlp": p_mlp,
            "ensemble": 0.3 * p_gbr + 0.7 * p_mlp,
        }
        for name, p in preds.items():
            rows.append(dict(fold=i + 1, period=f"{a}..{b}", n=len(te), model=name,
                             **evaluate(p, te["y"].values), mlp_epochs=eps if name == "mlp" else ""))
        print(f"fold {i+1} done ({a}..{b}, n={len(te)})", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(f"{OUT}/cv_metrics.csv", index=False)
    print(out.groupby("model")[["MAE", "RMSE", "R2"]].mean().round(2).sort_values("MAE"))


def daily_from_hourly(index, values, obs):
    s = pd.Series(values, index=index)
    return pd.DataFrame({"pred": s.resample("D").mean(), "obs": obs.resample("D").mean()}).dropna()


def alert_stats(daily, th, margin=0.0, use_upper=None):
    pred = (daily["pred"] + margin) if use_upper is None else use_upper
    obs = daily["obs"] >= th
    pr = pred >= th
    tp = int((pr & obs).sum()); fp = int((pr & ~obs).sum()); fn = int((~pr & obs).sum())
    prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-9)
    f2 = 5 * prec * rec / max(4 * prec + rec, 1e-9)
    return dict(precision=round(prec, 3), recall=round(rec, 3), f1=round(f1, 3), f2=round(f2, 3),
                tp=tp, fp=fp, fn=fn, positives=int(obs.sum()), days=len(daily))


def stage_select(d, feats):
    tr = d[d.index < VAL_START]
    va = d[(d.index >= VAL_START) & (d.index < VAL_END)]
    g = gbr().fit(tr[feats], tr["y"])
    q10 = gbr(loss="quantile", quantile=0.1, max_iter=500).fit(tr[feats], tr["y"])
    q90 = gbr(loss="quantile", quantile=0.9, max_iter=500).fit(tr[feats], tr["y"])
    m, sc, _, eps = fit_mlp(tr[feats].values, tr["y"].values, va[feats].values, va["y"].values)
    with torch.no_grad():
        p_mlp = m(torch.tensor(sc.transform(va[feats].values), dtype=torch.float32)).numpy()
    p_gbr = g.predict(va[feats])
    p = 0.3 * p_gbr + 0.7 * p_mlp
    print("val ensemble:", evaluate(p, va["y"].values))

    # split-conformal offsets for the 80% interval, calibrated on validation
    lo_r = va["y"].values - q10.predict(va[feats])
    hi_r = va["y"].values - q90.predict(va[feats])
    off_lo = float(np.quantile(lo_r, 0.10))
    off_hi = float(np.quantile(hi_r, 0.90))
    lo = q10.predict(va[feats]) + off_lo
    hi = q90.predict(va[feats]) + off_hi
    cov = float(((va["y"].values >= lo) & (va["y"].values <= hi)).mean())
    print(f"conformal offsets lo={off_lo:+.2f} hi={off_hi:+.2f} -> val coverage {cov:.3f}")

    daily = daily_from_hourly(va.index, p, va["y"])
    daily_hi = daily_from_hourly(va.index, hi, va["y"])
    sel = {"conformal": {"off_lo": round(off_lo, 3), "off_hi": round(off_hi, 3),
                         "val_coverage": round(cov, 3), "target_coverage": 0.80},
           "thresholds": {}}
    for th in THRESHOLDS:
        pers = va["pm_now"].resample("D").mean().reindex(daily.index).values
        base = alert_stats(daily, th, use_upper=pers)
        best = None
        for margin in (0, 2, 4, 6, 8, 10):
            st = alert_stats(daily, th, margin=margin)
            if best is None or st["f2"] > best[1]["f2"]:
                best = (margin, st)
        upper = alert_stats(daily, th, use_upper=daily_hi["pred"].values)
        sel["thresholds"][str(th)] = {"baseline_persistence": base,
                                      "best_margin": best[0], "central_plus_margin": best[1],
                                      "upper_bound_q90": upper}
        print(f"th={th}: persistence f1={base['f1']} rec={base['recall']} | "
              f"margin={best[0]} f1={best[1]['f1']} rec={best[1]['recall']} | "
              f"q90 rec={upper['recall']} f1={upper['f1']}")
    json.dump(sel, open(f"{OUT}/selection.json", "w"), indent=2)


def stage_final(d, feats):
    sel = json.load(open(f"{OUT}/selection.json"))
    tr = d[d.index < TEST_START]
    te = d[d.index >= TEST_START]
    print(f"train n={len(tr)} ({tr.index.min().date()}..{tr.index.max().date()}) "
          f"test n={len(te)} ({te.index.min().date()}..{te.index.max().date()})")

    # split off the last 12% of training for early stopping of the MLP
    cut = int(len(tr) * 0.88)
    tr_in, tr_es = tr.iloc[:cut], tr.iloc[cut:]
    mlp, scaler, best, eps = fit_mlp(tr_in[feats].values, tr_in["y"].values,
                                     tr_es[feats].values, tr_es["y"].values, epochs=120)
    g = gbr().fit(tr[feats], tr["y"])
    q10 = gbr(loss="quantile", quantile=0.1, max_iter=500).fit(tr[feats], tr["y"])
    q90 = gbr(loss="quantile", quantile=0.9, max_iter=500).fit(tr[feats], tr["y"])

    with torch.no_grad():
        p_mlp = mlp(torch.tensor(scaler.transform(te[feats].values), dtype=torch.float32)).numpy()
    p_gbr = g.predict(te[feats])
    p = 0.3 * p_gbr + 0.7 * p_mlp
    lo = q10.predict(te[feats]) + sel["conformal"]["off_lo"]
    hi = q90.predict(te[feats]) + sel["conformal"]["off_hi"]

    results = {"train_rows": int(len(tr)), "test_rows": int(len(te)),
               "train_period": [str(tr.index.min().date()), str(tr.index.max().date())],
               "test_period": [str(te.index.min().date()), str(te.index.max().date())],
               "mlp_epochs": int(eps), "models": {}, "daily": {}, "alerts": {},
               "coverage80": round(float(((te["y"].values >= lo) & (te["y"].values <= hi)).mean()), 3)}

    cand = {"persistence": te["pm_now"].values, "gbr": p_gbr, "mlp": p_mlp, "ensemble": p}
    for name, pred in cand.items():
        results["models"][name] = evaluate(pred, te["y"].values)
        print(name, results["models"][name])

    daily = daily_from_hourly(te.index, p, te["y"])
    daily_pers = te["pm_now"].resample("D").mean().reindex(daily.index)
    results["daily"]["ensemble"] = dict(
        MAE=round(float(mean_absolute_error(daily["obs"], daily["pred"])), 2),
        RMSE=round(float(mean_squared_error(daily["obs"], daily["pred"]) ** 0.5), 2),
        R2=round(float(r2_score(daily["obs"], daily["pred"])), 3),
        persistence_MAE=round(float(mean_absolute_error(daily["obs"], daily_pers)), 2),
        persistence_R2=round(float(r2_score(daily["obs"], daily_pers)), 3), days=int(len(daily)))
    print("daily:", results["daily"]["ensemble"])

    daily_hi = daily_from_hourly(te.index, hi, te["y"])
    for th in THRESHOLDS:
        s = sel["thresholds"][str(th)]
        results["alerts"][str(th)] = {
            "baseline_persistence": alert_stats(daily, th, use_upper=daily_pers.values),
            "central": alert_stats(daily, th),
            "central_plus_margin": alert_stats(daily, th, margin=s["best_margin"]),
            "upper_bound_q90": alert_stats(daily, th, use_upper=daily_hi["pred"].values),
            "chosen_margin": s["best_margin"],
        }
        print(f"alerts @{th}: {json.dumps(results['alerts'][str(th)])}")

    os.makedirs(MODELS, exist_ok=True)
    joblib.dump(g, f"{MODELS}/gbr_pm25_24h.joblib")
    joblib.dump(q10, f"{MODELS}/q10_pm25_24h.joblib")
    joblib.dump(q90, f"{MODELS}/q90_pm25_24h.joblib")
    joblib.dump(scaler, f"{MODELS}/mlp_scaler.joblib")
    torch.save({"state_dict": mlp.state_dict(), "n_features": len(feats),
                "arch": "128-64 relu dropout, Huber loss", "epochs": int(eps),
                "target": "pm2_5 at t+24h", "features": feats}, f"{MODELS}/mlp_pm25_24h.pth")
    json.dump({"features": feats, "horizon_hours": HORIZON, "ensemble_weights": {"gbr": 0.3, "mlp": 0.7},
               "conformal": sel["conformal"], "alert_margins": {k: v["best_margin"] for k, v in sel["thresholds"].items()},
               "thresholds_ugm3": THRESHOLDS},
              open(f"{MODELS}/model_card.json", "w"), indent=2)
    json.dump(results, open(f"{OUT}/metrics.json", "w"), indent=2)

    pd.DataFrame({"obs": te["y"], "pred": p, "pred_gbr": p_gbr, "pred_mlp": p_mlp,
                  "lo80": lo, "hi80": hi, "pm_now": te["pm_now"], "dust": te["dust_now"],
                  "pm10": te["pm10_now"]}).to_csv(f"{OUT}/test_predictions.csv")
    print("\nsaved models + metrics")


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "cv"
    d, feats = load_all()
    os.makedirs(OUT, exist_ok=True)
    {"cv": stage_cv, "select": stage_select, "final": stage_final}[stage](d, feats)
