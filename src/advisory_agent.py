"""Arabic air-quality advisory agent.

The agent turns a 24-hour PM2.5 forecast into a plain-language health message in
Egyptian Arabic. It runs as a small tool-using loop with an explicit guardrail:

  observe -> forecast -> assess -> choose audiences -> compose -> verify -> emit

Every number in the outgoing text is injected from the forecast object, and the
`verify` step rejects any message that contains a number the forecast does not
support, any tier/advice mismatch, or any Latin text beyond the allowed units.
The language layer is deterministic (templates), so the agent runs with no API
key and no model download. prompts/advisory_prompt.md carries the equivalent
prompt for an LLM language layer if one is available.
"""
import json
import re
import sys

import pandas as pd

from model_io import Forecaster

TIERS = [
    (0, 15, "good"),
    (15, 25, "moderate"),
    (25, 50, "sensitive"),
    (50, 10_000, "unhealthy"),
]

TIER_AR = {
    "good": "كويس",
    "moderate": "متوسط",
    "sensitive": "وحش لحساسية الصدر",
    "unhealthy": "غير صحي",
}

HEADER = {
    "good": "هوا القاهرة",
    "moderate": "هوا القاهرة",
    "sensitive": "تنبيه هوا القاهرة",
    "unhealthy": "تحذير هوا القاهرة",
}

ADVICE = {
    "good": "المستوى تحت حد منظمة الصحة العالمية (15 ميكروجرام/م³). يوم مناسب للخروج والرياضة بره.",
    "moderate": "أعلى من حد منظمة الصحة العالمية شوية. الناس العادية مش هتحس بفرق، لكن اللي عندهم ربو أو حساسية ياخدوا بالهم.",
    "sensitive": "أعلى من المستوى الآمن. اللي عندهم ربو أو حساسية، والأطفال، وكبار السن، والحوامل يقللوا المجهود بره، واقفلوا الشبابيك في ساعات الذروة.",
    "unhealthy": "مستوى غير صحي. قلل الخروج للضروري، ولو خرجت البس ماسك N95، واقفل الشبابيك وشغّل فلتر الهوا لو موجود.",
}

AUDIENCE_LINE = {
    "general": "",
    "asthma": "أصحاب الربو: خد البخاخ معاك.",
    "schools": "المدارس: يفضل تأجيل الرياضة والفسح بره النهاردة.",
    "outdoor_workers": "الشغل بره: خد راحات في مكان مقفول، والبس ماسك.",
}

WEEKDAYS = ["الاتنين", "التلات", "الأربع", "الخميس", "الجمعة", "السبت", "الحد"]
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
          "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
ALLOWED_LATIN = ["PM2.5", "N95", "µg/m³"]


def classify(mean_value: float) -> str:
    for lo, hi, name in TIERS:
        if lo <= mean_value < hi:
            return name
    return "unhealthy"


def arabic_date(ts: pd.Timestamp) -> str:
    return f"{WEEKDAYS[ts.weekday()]} {ts.day} {MONTHS[ts.month - 1]}"


def compose(tier: str, audiences: list, facts: dict) -> dict:
    """Build one message per audience from injected numbers only."""
    date = arabic_date(facts["issue_time"])
    head = f"{HEADER[tier]} — {date}"
    body = (f"متوسط PM2.5 المتوقع خلال 24 ساعة: {facts['mean']:.0f} ميكروجرام/م³، "
            f"والنطاق المتوقع {facts['lo']:.0f}–{facts['hi']:.0f}.")
    parts = [head, body, ADVICE[tier]]
    if facts.get("dust_note"):
        parts.append("فيه احتمال عاصفة ترابية، والأرقام ممكن تطلع أعلى من كده.")
    messages = {}
    for a in audiences:
        extra = AUDIENCE_LINE.get(a, "")
        messages[a] = "\n".join(parts + ([extra] if extra else []))
    return messages


def verify(text: str, facts: dict, tier: str) -> tuple:
    """Guardrail: numbers, tier consistency, script and length."""
    issues = []
    allowed = {round(float(facts[k])) for k in ("mean", "lo", "hi")}
    allowed |= {15, 25, 50, facts["issue_time"].day, facts["issue_time"].year, 24, 2.5, 95}
    scan = text
    for token in ALLOWED_LATIN:
        scan = scan.replace(token, " ")
    found = {int(n) for n in re.findall(r"\d+", scan)}
    stray = {n for n in found if n not in allowed}
    if stray:
        issues.append(f"numbers not backed by the forecast: {sorted(stray)}")
    if ADVICE[tier].split(".")[0][:20] not in text:
        issues.append("advice text does not match the tier")
    latin = text
    for token in ALLOWED_LATIN:
        latin = latin.replace(token, "")
    if re.search(r"[A-Za-z]", latin):
        issues.append("unexpected Latin text in an Arabic advisory")
    if len(text) > 420:
        issues.append(f"message too long for a notification ({len(text)} chars)")
    return (not issues), issues


class AdvisoryAgent:
    """Deterministic tool-using agent; the trace records each step."""

    def __init__(self, forecaster: Forecaster, city: str = "Cairo", memory_path: str = None):
        self.fx = forecaster
        self.city = city
        self.memory_path = memory_path
        self.memory = {}
        if memory_path:
            try:
                self.memory = json.load(open(memory_path))
            except FileNotFoundError:
                self.memory = {}

    def run(self, raw: pd.DataFrame, issue_time: pd.Timestamp = None) -> dict:
        trace = []
        raw = raw.sort_index()
        issue_time = pd.Timestamp(issue_time) if issue_time is not None else raw.index.max()
        trace.append({"step": "observe", "detail": f"{len(raw)} hourly rows, latest {raw.index.max()}"})

        # the frame must extend 24h past the issue time so the next-day weather
        # columns exist; only rows at or before the issue time are used as inputs
        preds = self.fx.predict_frame(raw)
        preds = preds[preds.index <= issue_time]
        window = preds[(preds["target_time"] > issue_time) &
                       (preds["target_time"] <= issue_time + pd.Timedelta(hours=24))]
        if len(window) < 12:
            raise ValueError(
                f"only {len(window)} forecast hours in the window: the input frame must cover "
                f"24h of weather after the issue time (the forecast API supplies it in production)")
        trace.append({"step": "forecast", "detail": f"{len(window)} hourly predictions, "
                                                     f"ensemble of GBR and MLP"})

        facts = {
            "issue_time": issue_time,
            "mean": float(window["yhat"].mean()),
            "lo": float(window["lo80"].mean()),
            "hi": float(window["hi80"].mean()),
            "dust_max": float(raw["dust"].loc[issue_time - pd.Timedelta(hours=24):issue_time].max()),
            "pm_now": float(raw["pm2_5"].loc[issue_time]),
        }
        facts["dust_note"] = bool(facts["dust_max"] > 150 or facts["hi"] >= 50)
        tier = classify(facts["mean"])
        trace.append({"step": "assess", "detail": f"24h mean {facts['mean']:.1f} ug/m3 -> tier '{tier}', "
                                                  f"interval {facts['lo']:.1f}-{facts['hi']:.1f}"})

        audiences = ["general"]
        if tier in ("sensitive", "unhealthy"):
            audiences += ["asthma", "schools"]
        if tier == "unhealthy":
            audiences += ["outdoor_workers"]
        if issue_time.weekday() >= 4 and "schools" in audiences:
            audiences.remove("schools")  # Friday/Saturday weekend in Egypt
        trace.append({"step": "choose_audiences", "detail": ", ".join(audiences)})

        messages = compose(tier, audiences, facts)
        trace.append({"step": "compose", "detail": f"{len(messages)} message(s) in Egyptian Arabic"})

        checks = {a: verify(t, facts, tier) for a, t in messages.items()}
        ok = all(c[0] for c in checks.values())
        trace.append({"step": "verify", "detail": "all checks passed" if ok else
                      json.dumps({a: c[1] for a, c in checks.items()}, ensure_ascii=False)})
        if not ok:
            raise RuntimeError("guardrail rejected the message: " + json.dumps(checks, ensure_ascii=False))

        key = f"{self.city}:{tier}"
        repeated = self.memory.get("last_tier") == tier and \
            self.memory.get("last_date") == str(issue_time.date())
        self.memory.update({"last_tier": tier, "last_date": str(issue_time.date())})
        if self.memory_path:
            json.dump(self.memory, open(self.memory_path, "w"))
        trace.append({"step": "emit", "detail": f"sent to {len(messages)} audience(s), repeated={repeated}"})

        return {"city": self.city, "issue_time": str(issue_time), "tier": tier,
                "forecast": {k: round(v, 2) if isinstance(v, float) else v for k, v in facts.items()
                             if k != "issue_time"},
                "messages": messages, "trace": trace, "checks_ok": ok}


if __name__ == "__main__":
    sys.path.insert(0, "src")
    from features import load_frame

    df = load_frame("data/aq.json", "data/weather.json")
    agent = AdvisoryAgent(Forecaster("models"), memory_path="build/agent_memory.json")
    issue = pd.Timestamp("2026-12-21 12:00")
    out = agent.run(df, issue)
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
