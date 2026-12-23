import sys
import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import (average_precision_score, mean_absolute_error, mean_squared_error,
                             r2_score, roc_auc_score)

sys.path.insert(0, "src")
from experiments import add_future_weather, fit_mlp, metrics
from features import HORIZON, build_features, load_frame

df = load_frame("data/aq.json", "data/weather.json")
X = build_features(df)
Xb = add_future_weather(df, X)
y = df["pm2_5"].shift(-HORIZON).rename("y")
d = pd.concat([Xb, y, df["pm2_5"].rename("pm_now"), df["pm10"].rename("pm10"),
               df["dust"].rename("dust")], axis=1).dropna()
feats = list(Xb.columns)
tr = d[d.index < "2025-07-01"]; va = d[(d.index >= "2025-07-01") & (d.index < "2026-01-01")]; te = d[d.index >= "2026-01-01"]

# MLP
model, sc, best, eps = fit_mlp(tr[feats].values, tr["y"].values, va[feats].values, va["y"].values)
with torch.no_grad():
    p_mlp_va = model(torch.tensor(sc.transform(va[feats].values), dtype=torch.float32)).numpy()
    p_mlp_te = model(torch.tensor(sc.transform(te[feats].values), dtype=torch.float32)).numpy()
print("MLP epochs", eps, "val loss", round(best, 3))
print(pd.DataFrame([metrics("mlp-val", p_mlp_va, va["y"].values), metrics("mlp-test", p_mlp_te, te["y"].values)]).to_string(index=False))

gbr = HistGradientBoostingRegressor(max_iter=800, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=20,
                                    l2_regularization=1.0, early_stopping=True, validation_fraction=0.12, random_state=0).fit(tr[feats], tr["y"])
p_gbr_va = gbr.predict(va[feats]); p_gbr_te = gbr.predict(te[feats])
q90 = HistGradientBoostingRegressor(loss="quantile", quantile=0.9, max_iter=500, learning_rate=0.05,
                                    max_leaf_nodes=31, min_samples_leaf=20, l2_regularization=1.0,
                                    early_stopping=True, validation_fraction=0.12, random_state=0).fit(tr[feats], tr["y"])
q10 = HistGradientBoostingRegressor(loss="quantile", quantile=0.1, max_iter=500, learning_rate=0.05,
                                    max_leaf_nodes=31, min_samples_leaf=20, l2_regularization=1.0,
                                    early_stopping=True, validation_fraction=0.12, random_state=0).fit(tr[feats], tr["y"])
print("\nensembles:")
for w in (0.0, 0.3, 0.5, 0.7):
    pv = w * p_gbr_va + (1 - w) * p_mlp_va; pt = w * p_gbr_te + (1 - w) * p_mlp_te
    print(pd.DataFrame([metrics(f"val w={w}", pv, va["y"].values), metrics(f"test w={w}", pt, te["y"].values)]).to_string(index=False))

# interval coverage on test
lo_te = q10.predict(te[feats]); hi_te = q90.predict(te[feats])
cov = ((te["y"].values >= lo_te) & (te["y"].values <= hi_te)).mean()
print(f"\n80% interval coverage on test: {cov:.3f}")

# daily-level alert classifier: issue at 12:00, target = mean of next 24h
def daily_table(frame):
    g = frame.groupby(frame.index.floor("D"))
    rows = pd.DataFrame({
        "obs_next24": frame["y"].resample("D").mean(),
        "now24": frame["pm_now"].resample("D").mean(),
        "pred_gbr": pd.Series(p_gbr_va if frame is va else p_gbr_te if frame is te else np.nan, index=frame.index).resample("D").mean(),
        "pred_q90": pd.Series(q90.predict(frame[feats]), index=frame.index).resample("D").mean(),
        "dust": frame["dust"].resample("D").max(),
        "pm10": frame["pm10"].resample("D").mean(),
    })
    return rows.dropna()

dva, dte = daily_table(va), daily_table(te)
print("\nval days", len(dva), "test days", len(dte))

# classifier on hourly rows predicting "next-24h daily mean >= 25" (label broadcast per hour)
for th in (25, 50):
    lab = (d["y"].resample("D").mean() >= th).reindex(d.index.floor("D")).values
    clf = HistGradientBoostingClassifier(max_iter=400, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=40, l2_regularization=1.0,
                                         early_stopping=True, validation_fraction=0.12, random_state=0,
                                         class_weight="balanced")
    clf.fit(tr[feats], lab[tr.index.isin(tr.index)])
    pv = clf.predict_proba(va[feats])[:, 1]; pt = clf.predict_proba(te[feats])[:, 1]
    print(f"\nclassifier >= {th}: val AUC={roc_auc_score(lab[va.index.isin(va.index)], pv):.3f} "
          f"AP={average_precision_score(lab[va.index.isin(va.index)], pv):.3f} | "
          f"test AUC={roc_auc_score(lab[te.index.isin(te.index)], pt):.3f} AP={average_precision_score(lab[te.index.isin(te.index)], pt):.3f}")

# top test days for error analysis
dd = dte.copy(); dd["err"] = dd["pred_gbr"] - dd["obs_next24"]
print("\nworst under-predictions on test:")
print(dd.sort_values("err").head(8)[["obs_next24", "pred_gbr", "pred_q90", "now24", "dust", "pm10"]].round(1).to_string())
print("\nworst over-predictions on test:")
print(dd.sort_values("err").tail(5)[["obs_next24", "pred_gbr", "pred_q90", "now24", "dust", "pm10"]].round(1).to_string())
