"""How often would the advisory agent have warned, and was it right?

Runs the message layer for every day of the held-out year (issue time 12:00
local) and compares the tier it issued with the observed 24h mean.
"""
import json
import sys

import pandas as pd

sys.path.insert(0, "src")
from advisory_agent import AdvisoryAgent, compose, verify
from features import load_frame
from model_io import Forecaster

raw = load_frame("data/aq.json", "data/weather.json")
fx = Forecaster("models")
preds = fx.predict_frame(raw)

rows = []
for day in pd.date_range("2026-01-02", "2026-12-21", freq="D"):
    issue = day + pd.Timedelta(hours=12)
    w = preds[(preds["target_time"] > issue) & (preds["target_time"] <= issue + pd.Timedelta(hours=24))]
    if len(w) < 12:
        continue
    facts = {"issue_time": issue, "mean": float(w["yhat"].mean()), "lo": float(w["lo80"].mean()),
             "hi": float(w["hi80"].mean()),
             "dust_max": float(raw["dust"].loc[issue - pd.Timedelta(hours=24):issue].max())}
    facts["dust_note"] = bool(facts["dust_max"] > 150 or facts["hi"] >= 50)
    tier = "unhealthy" if facts["mean"] >= 50 else "sensitive" if facts["mean"] >= 25 else \
        "moderate" if facts["mean"] >= 15 else "good"
    audiences = ["general"] + (["asthma", "schools"] if tier in ("sensitive", "unhealthy") else []) + \
        (["outdoor_workers"] if tier == "unhealthy" else [])
    msgs = compose(tier, audiences, facts)
    ok = all(verify(t, facts, tier)[0] for t in msgs.values())
    obs = float(raw["pm2_5"].loc[issue:issue + pd.Timedelta(hours=23)].mean())
    rows.append(dict(date=str(issue.date()), tier=tier, mean=round(facts["mean"], 1),
                     hi=round(facts["hi"], 1), obs=round(obs, 1), messages=len(msgs),
                     chars=max(len(t) for t in msgs.values()), guardrail_ok=ok))

df = pd.DataFrame(rows)
df.to_csv("build/agent_days.csv", index=False)
warn = df["tier"].isin(["sensitive", "unhealthy"])
obs_bad = df["obs"] >= 25
obs_very = df["obs"] >= 50
res = {
    "days": int(len(df)),
    "tier_counts": df["tier"].value_counts().to_dict(),
    "warned_days": int(warn.sum()),
    "days_observed_above_25": int(obs_bad.sum()),
    "recall_25": round(float((warn & obs_bad).sum() / max(obs_bad.sum(), 1)), 3),
    "precision_25": round(float((warn & obs_bad).sum() / max(warn.sum(), 1)), 3),
    "days_observed_above_50": int(obs_very.sum()),
    "warned_unhealthy_days": int((df["tier"] == "unhealthy").sum()),
    "caught_50": int(((df["tier"] == "unhealthy") & obs_very).sum()),
    "guardrail_pass_rate": round(float(df["guardrail_ok"].mean()), 3),
    "mean_chars": int(df["chars"].mean()),
    "max_chars": int(df["chars"].max()),
    "mean_messages_per_day": round(float(df["messages"].mean()), 2),
}
json.dump(res, open("build/agent_eval.json", "w"), indent=2)
print(json.dumps(res, indent=2))
