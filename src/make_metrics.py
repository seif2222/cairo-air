"""Rebuild build/metrics.json with the deployed weather path as the headline
and the observed-weather run kept beside it as the optimistic bound."""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from features import load_frame

THRESHOLDS = [15, 25, 50]
df = load_frame("data/aq.json", "data/weather.json")
y = df["pm2_5"].shift(-24)
pers = df["pm2_5"]


def tier(v):
    return 0 if v < 15 else 1 if v < 25 else 2 if v < 50 else 3


def alert_stats(g, thr, margin=0.0, series=None):
    s = (g["pred"] + margin) if series is None else series
    warn = s >= thr
    truth = g["obs"] >= thr
    tp = int((warn & truth).sum()); fp = int((warn & ~truth).sum()); fn = int((~warn & truth).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    beta = 2.0
    f2 = ((1 + beta ** 2) * prec * rec / (beta ** 2 * prec + rec)) if prec + rec else 0.0
    return {"precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3),
            "f2": round(f2, 3), "tp": tp, "fp": fp, "fn": fn,
            "positives": int(truth.sum()), "days": int(len(g))}


def block(path):
    p = pd.read_csv(path, index_col=0, parse_dates=True)
    if "yhat" not in p.columns:
        p = p.rename(columns={"pred": "yhat"})
    p["obs"] = y.reindex(p.index)
    p["pers"] = pers.reindex(p.index)
    p = p[p["obs"].notna()]
    p["day"] = p.index.normalize()
    g = p.groupby("day").agg(pred=("yhat", "mean"), obs=("obs", "mean"), pers=("pers", "mean"),
                             hi=("hi80", "mean"), lo=("lo80", "mean"))
    out = {"days": int(len(g))}
    de = g["pred"] - g["obs"]
    out["daily"] = {"MAE": round(float(de.abs().mean()), 2),
                    "RMSE": round(float(np.sqrt((de ** 2).mean())), 2),
                    "R2": round(float(1 - (de ** 2).sum() / ((g["obs"] - g["obs"].mean()) ** 2).sum()), 3),
                    "persistence_MAE": round(float((g["pers"] - g["obs"]).abs().mean()), 2),
                    "persistence_R2": round(float(1 - ((g["pers"] - g["obs"]) ** 2).sum() /
                                                   ((g["obs"] - g["obs"].mean()) ** 2).sum()), 3),
                    "days": int(len(g))}
    out["tier_acc"] = round(float((g["pred"].map(tier) == g["obs"].map(tier)).mean()), 3)
    out["tier_acc_persistence"] = round(float((g["pers"].map(tier) == g["obs"].map(tier)).mean()), 3)
    alerts = {}
    for th in THRESHOLDS:
        alerts[str(th)] = {
            "baseline_persistence": alert_stats(g, th, series=g["pers"]),
            "central": alert_stats(g, th),
            "central_plus_margin": alert_stats(g, th, margin=4.0),
            "upper_bound_q90": alert_stats(g, th, series=g["hi"]),
        }
    out["alerts"] = alerts
    cov = float(((p["obs"] >= p["lo80"]) & (p["obs"] <= p["hi80"])).mean())
    out["coverage80"] = round(cov, 3)
    out["hours"] = int(len(p))
    return out


old = json.load(open("build/metrics.json"))
gap = json.load(open("build/weather_gap.json"))

# persistence on the same rows as the deployed run
_p = pd.read_csv("build/test_predictions_deployed.csv", index_col=0, parse_dates=True)
_t = y.loc[_p.index]
_pe = pers.loc[_p.index]
_err = _pe - _t
persistence = {"mae": round(float(_err.abs().mean()), 2),
               "rmse": round(float(np.sqrt((_err ** 2).mean())), 2),
               "r2": round(float(1 - (_err ** 2).sum() / ((_t - _t.mean()) ** 2).sum()), 3),
               "bias": round(float(_err.mean()), 2)}

deployed = block("build/test_predictions_deployed.csv")
observed = block("build/test_predictions.csv")

metrics = {
    "train_rows": old["train_rows"],
    "test_rows": deployed["hours"],
    "train_period": old["train_period"],
    "test_period": old["test_period"],
    "mlp_epochs": old["mlp_epochs"],
    "weather_path": ("headline = deployed: the nine next-day weather inputs come from Open-Meteo's "
                     "archived 24-hour-lead forecasts. 'observed' = the same rows scored with archived "
                     "observed weather, i.e. the optimistic bound."),
    "hours": {"collected": 38520, "modelled": 38520 - 140, "dropped_edge": 140},
    "models": {
        "persistence": {"MAE": persistence["mae"], "RMSE": persistence["rmse"],
                        "R2": persistence["r2"], "bias": persistence["bias"]},
        **{k: v for k, v in gap["models_deployed"].items() if k not in ("rows", "path")},
    },
    "daily": {"ensemble": deployed["daily"]},
    "alerts": deployed["alerts"],
    "coverage80": deployed["coverage80"],
    "tier_acc": deployed["tier_acc"],
    "observed": {
        "models": {k: v for k, v in gap["models_observed"].items() if k not in ("rows", "path")},
        "daily": {"ensemble": observed["daily"]},
        "alerts": observed["alerts"],
        "coverage80": observed["coverage80"],
        "tier_acc": observed["tier_acc"],
        "hours": observed["hours"],
    },
    "margin_note": {
        "chosen_on": "validation (2025-H2)",
        "margin_ugm3": 4,
        "val_f1_model": 0.545, "val_f1_persistence": 0.585,
        "val_recall_model": 0.951, "val_recall_persistence": 0.585,
        "test_f1_model": deployed["alerts"]["25"]["central_plus_margin"]["f1"],
        "test_f1_persistence": deployed["alerts"]["25"]["baseline_persistence"]["f1"],
        "shipped": False,
    },
}
json.dump(metrics, open("build/metrics.json", "w"), indent=1)

print(json.dumps({k: metrics[k] for k in ("models", "daily", "coverage80", "tier_acc")}, indent=1))
print("alerts 25 deployed:", json.dumps(metrics["alerts"]["25"], indent=1))
print("alerts 50 deployed:", json.dumps(metrics["alerts"]["50"]["central"]))
print("observed:", json.dumps(metrics["observed"]["models"]["ensemble"]), metrics["observed"]["daily"]["ensemble"])
