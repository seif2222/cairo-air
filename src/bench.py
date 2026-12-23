import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from features import load_frame, build_features, HORIZON
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

df = load_frame("data/aq.json", "data/weather.json")
X = build_features(df)
y = df["pm2_5"].shift(-HORIZON).rename("y")
d = pd.concat([X, y, df["pm2_5"].rename("pm_now")], axis=1).dropna()
print("rows:", len(d), d.index.min(), "->", d.index.max())
print("pm2_5 now:", {k: round(v, 2) for k, v in d["pm_now"].describe().to_dict().items()})
print("y stats:", {k: round(v, 2) for k, v in d["y"].describe().to_dict().items()})

train = d[d.index < "2025-07-01"]
val = d[(d.index >= "2025-07-01") & (d.index < "2026-01-01")]
test = d[d.index >= "2026-01-01"]
print("train/val/test:", len(train), len(val), len(test), "| test:", test.index.min().date(), "->", test.index.max().date())
feats = list(X.columns)


def met(name, p, t):
    print(f"{name:22s} MAE={mean_absolute_error(t, p):6.2f} RMSE={mean_squared_error(t, p) ** 0.5:6.2f} "
          f"R2={r2_score(t, p):6.3f} bias={np.mean(p - t):+6.2f}")


clim = train.groupby([train.index.month, train.index.hour])["y"].mean()
for split_name, s in (("VAL", val), ("TEST", test)):
    print("==", split_name)
    met("persistence", s["pm_now"].values, s["y"].values)
    p_clim = pd.Series(list(zip(s.index.month, s.index.hour)), index=s.index).map(clim).values
    met("climatology", p_clim, s["y"].values)
    r = Ridge(alpha=1.0).fit(train[feats], train["y"])
    met("ridge", r.predict(s[feats]), s["y"].values)
    g = HistGradientBoostingRegressor(max_iter=600, learning_rate=0.05, max_leaf_nodes=31,
                                      l2_regularization=1.0, early_stopping=True,
                                      validation_fraction=0.15, random_state=0)
    g.fit(train[feats], train["y"])
    met("hist-gbr", g.predict(s[feats]), s["y"].values)
    print("   n_iter:", g.n_iter_)

d24 = pd.DataFrame({"pred_gbr": pd.Series(g.predict(test[feats]), index=test.index),
                    "pred_pers": test["pm_now"], "obs": test["y"]}).resample("D").mean().dropna()
print("\nTest daily means:", len(d24), "days")
for th in (15, 25, 50):
    obs = d24["obs"] >= th
    print(f" threshold {th}: {obs.mean() * 100:.1f}% of days above")
    for m in ("pred_gbr", "pred_pers"):
        pred = d24[m] >= th
        tp = int((pred & obs).sum()); fp = int((pred & ~obs).sum()); fn = int((~pred & obs).sum())
        prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
        f1 = 2 * prec * rec / max(prec + rec, 1e-9)
        print(f"   {m}: precision={prec:.2f} recall={rec:.2f} f1={f1:.2f} (tp={tp} fp={fp} fn={fn})")
