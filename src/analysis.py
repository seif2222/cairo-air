"""Error analysis, social-indicator stats and figures from the held-out 2026 test year."""
import json
import sys

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from sklearn.inspection import permutation_importance

sys.path.insert(0, "src")
from features import build_features, load_frame
from train import MLP, load_all

plt.rcParams.update({"figure.dpi": 150, "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25})

TIERS = [(0, 15, "Good"), (15, 25, "Moderate"), (25, 50, "Sensitive groups"), (50, 1e9, "Unhealthy")]


def tier(v):
    for lo, hi, name in TIERS:
        if lo <= v < hi:
            return name
    return "Unhealthy"


def main():
    d, feats = load_all()
    te = d[d.index >= "2026-01-01"]
    pred = pd.read_csv("build/test_predictions.csv", index_col=0, parse_dates=True)
    gbr = joblib.load("models/gbr_pm25_24h.joblib")

    # ---- tier confusion (daily means) ----
    daily = pred[["obs", "pred", "pm_now"]].resample("D").mean().dropna()
    daily["tier_obs"] = daily["obs"].map(tier)
    daily["tier_pred"] = daily["pred"].map(tier)
    daily["tier_pers"] = daily["pm_now"].map(tier)
    order = [t[2] for t in TIERS]
    cm = pd.crosstab(daily["tier_obs"], daily["tier_pred"]).reindex(index=order, columns=order).fillna(0).astype(int)
    acc = float((daily["tier_obs"] == daily["tier_pred"]).mean())
    acc_pers = float((daily["tier_obs"] == daily["tier_pers"]).mean())
    within1 = float((daily["tier_obs"].map({t: i for i, t in enumerate(order)}) -
                     daily["tier_pred"].map({t: i for i, t in enumerate(order)})).abs().le(1).mean())

    # ---- monthly error ----
    monthly = pred[["obs", "pred"]].resample("ME").apply(lambda x: np.nan).dropna()
    mrows = []
    for m, g in pred.groupby(pred.index.to_period("M")):
        mrows.append(dict(month=str(m), n=len(g), mae=round(float((g["obs"] - g["pred"]).abs().mean()), 2),
                          bias=round(float((g["pred"] - g["obs"]).mean()), 2),
                          obs_mean=round(float(g["obs"].mean()), 1), dust=round(float(g["dust"].mean()), 1)))
    monthly = pd.DataFrame(mrows)

    # ---- worst days ----
    dd = pred.resample("D").agg({"obs": "mean", "pred": "mean", "pm10": "mean", "dust": "max"})
    dd["err"] = dd["pred"] - dd["obs"]
    worst = dd.sort_values("err").head(10).round(1)
    over = dd.sort_values("err").tail(5).round(1)

    # ---- permutation importance ----
    sample = te.sample(n=min(2000, len(te)), random_state=0)
    pi = permutation_importance(gbr, sample[feats], sample["y"], scoring="neg_mean_absolute_error",
                                n_repeats=5, random_state=0, n_jobs=2)
    imp = pd.Series(pi.importances_mean, index=feats).sort_values(ascending=False).head(15).round(3)

    out = dict(tier_accuracy=round(acc, 3), tier_accuracy_persistence=round(acc_pers, 3),
               tier_within_one=round(within1, 3), tier_confusion=cm.to_dict(),
               monthly=monthly.to_dict("records"),
               worst_days=worst.reset_index().astype(str).to_dict("records"),
               over_days=over.reset_index().astype(str).to_dict("records"),
               importance=imp.to_dict(),
               test_days=len(daily),
               days_above=({str(t): int((daily["obs"] >= t).sum()) for t in (15, 25, 50)}),
               warned_days=({str(t): int((daily["pred"] >= t).sum()) for t in (15, 25, 50)}),
               obs_mean=round(float(pred["obs"].mean()), 2), pred_mean=round(float(pred["pred"].mean()), 2))
    json.dump(out, open("build/analysis.json", "w"), indent=2, default=str)
    print(json.dumps({k: v for k, v in out.items() if k not in ("monthly", "worst_days", "over_days")}, indent=2)[:2500])
    print("\nmonthly:\n", monthly.to_string(index=False))
    print("\nworst days:\n", worst.to_string())

    # ---------- figures ----------
    df = load_frame("data/aq.json", "data/weather.json")
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    m = df["pm2_5"].resample("ME").mean()
    ax.plot(m.index, m.values, color="#B3541E", lw=1.6)
    ax.axhline(15, color="#4C72B0", ls="--", lw=1, label="WHO 24h guideline 15")
    ax.axhline(25, color="#C44E52", ls=":", lw=1, label="WHO interim target 25")
    ax.set_ylabel("PM2.5 (µg/m³)")
    ax.set_title("Cairo monthly mean PM2.5, Aug 2022 – Dec 2026 (Open-Meteo/CAMS)")
    ax.legend(frameon=False, fontsize=7)
    fig.tight_layout(); fig.savefig("figs/fig1_climatology.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    ax.plot(daily.index, daily["obs"], color="#333333", lw=1.2, label="observed 24h mean")
    ax.plot(daily.index, daily["pred"], color="#B3541E", lw=1.2, label="forecast 24h mean")
    ax.fill_between(daily.index, pred["lo80"].resample("D").mean(), pred["hi80"].resample("D").mean(),
                    color="#B3541E", alpha=0.15, label="80% band (test coverage 0.73)")
    ax.axhline(25, color="#C44E52", ls=":", lw=1)
    ax.set_ylabel("PM2.5 (µg/m³)")
    ax.set_title("Held-out year 2026: daily-mean forecast vs observation (Cairo)")
    ax.legend(frameon=False, fontsize=7, ncol=3)
    fig.tight_layout(); fig.savefig("figs/fig2_test_series.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(4.4, 4.0))
    sc = ax.scatter(pred["obs"], pred["pred"], s=8, alpha=0.45, c=np.log1p(pred["dust"]), cmap="YlOrBr")
    lim = [0, 130]
    ax.plot(lim, lim, color="#333333", lw=1, ls="--")
    ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("observed PM2.5 24h ahead (µg/m³)"); ax.set_ylabel("forecast (µg/m³)")
    ax.set_title("Hourly forecast, 2026 (R²=0.56)")
    fig.colorbar(sc, ax=ax, label="log dust")
    fig.tight_layout(); fig.savefig("figs/fig3_scatter.png"); plt.close(fig)

    cv = pd.read_csv("build/cv_metrics.csv")
    met = json.load(open("build/metrics.json"))
    models = ["persistence", "climatology", "ridge", "gbr", "mlp", "ensemble"]
    cvmae = cv.groupby("model")["MAE"].mean().reindex(models)
    cvr2 = cv.groupby("model")["R2"].mean().reindex(models)
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.9))
    colors = ["#999999"] + ["#4C72B0"] * 4 + ["#B3541E"]
    axes[0].bar(range(len(models)), cvmae.values, color=colors)
    axes[0].set_xticks(range(len(models))); axes[0].set_xticklabels(models, rotation=30, ha="right", fontsize=7)
    axes[0].set_ylabel("MAE (µg/m³)"); axes[0].set_title("Walk-forward CV: MAE (lower is better)")
    for i, v in enumerate(cvmae.values):
        axes[0].text(i, v + 0.08, f"{v:.2f}", ha="center", fontsize=7)
    axes[1].bar(range(len(models)), cvr2.values, color=colors)
    axes[1].set_xticks(range(len(models))); axes[1].set_xticklabels(models, rotation=30, ha="right", fontsize=7)
    axes[1].set_ylabel("R²"); axes[1].set_title("Walk-forward CV: R² (higher is better)")
    for i, v in enumerate(cvr2.values):
        axes[1].text(i, v + 0.01, f"{v:.2f}", ha="center", fontsize=7)
    fig.tight_layout(); fig.savefig("figs/fig4_models.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.0, 2.9))
    a = met["alerts"]["25"]
    labels = ["persistence", "forecast", "forecast+4"]
    keys = ["baseline_persistence", "central", "central_plus_margin"]
    x = np.arange(3); w = 0.26
    for i, metric in enumerate(["precision", "recall", "f1"]):
        vals = [a[k][metric] for k in keys]
        ax.bar(x + (i - 1) * w, vals, w, label=metric)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, 1.05); ax.set_title("Alert for 24h mean ≥ 25 µg/m³ (2026 test, 104 days)")
    ax.legend(frameon=False, fontsize=7, ncol=3)
    fig.tight_layout(); fig.savefig("figs/fig5_alerts.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    top = imp.iloc[::-1]
    ax.barh(range(len(top)), top.values, color="#4C72B0")
    ax.set_yticks(range(len(top))); ax.set_yticklabels(top.index, fontsize=7)
    ax.set_xlabel("increase in MAE when shuffled (µg/m³)")
    ax.set_title("Permutation importance, GBR (2026 test sample)")
    fig.tight_layout(); fig.savefig("figs/fig6_importance.png"); plt.close(fig)

    # architecture diagram
    fig, ax = plt.subplots(figsize=(7.6, 2.6))
    ax.set_xlim(0, 10); ax.set_ylim(0, 4); ax.axis("off")
    boxes = [(0.15, "Open-Meteo\nair quality +\nweather (free)", "#DCE6F1"),
             (2.15, "Feature\npipeline\n(57 features)", "#DCE6F1"),
             (4.15, "GBR + MLP\nensemble\n24h forecast", "#FBE3D6"),
             (6.15, "Quantile\ninterval +\ntier rule", "#FBE3D6"),
             (8.15, "Arabic advisory\nagent (tools +\nguardrail)", "#D6E8D4")]
    for x0, text, color in boxes:
        ax.add_patch(FancyBboxPatch((x0, 1.2), 1.7, 1.6, boxstyle="round,pad=0.06", fc=color, ec="#555555"))
        ax.text(x0 + 0.85, 2.0, text, ha="center", va="center", fontsize=7.5)
    for x0 in (1.9, 3.9, 5.9, 7.9):
        ax.add_patch(FancyArrowPatch((x0, 2.0), (x0 + 0.22, 2.0), arrowstyle="-|>", mutation_scale=10, color="#555555"))
    ax.text(0.15, 0.55, "training: Aug 2022 – Dec 2025 (29,866 hours)   ·   evaluation: Jan – Dec 2026 (8,514 hours, never seen)",
            fontsize=7, color="#444444")
    fig.tight_layout(); fig.savefig("figs/fig7_architecture.png"); plt.close(fig)
    print("\nfigures written")


if __name__ == "__main__":
    main()
