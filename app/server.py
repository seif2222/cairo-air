"""CairoAir web app: one command, no keys.

    python3 app/server.py            # http://127.0.0.1:8000
    python3 app/server.py --port 9000 --mode sample

Serves the static UI and a small JSON API. The forecast comes from the same
saved artifacts as the command-line tools (models/mlp_pm25_24h.pth + GBR +
quantile models); nothing is retrained and nothing is invented in the browser.
Live mode calls the two free Open-Meteo endpoints; if the network is down the
app falls back to the bundled sample hours and says so in the UI.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.chdir(ROOT)

from advisory_agent import compose, verify  # noqa: E402
from features import build_features  # noqa: E402
from model_io import Forecaster, add_future_weather  # noqa: E402

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
LAT, LON, TZ = 30.0444, 31.2357, "Africa/Cairo"
AQ_VARS = ["pm2_5", "pm10", "nitrogen_dioxide", "ozone", "sulphur_dioxide",
           "carbon_monoxide", "dust", "aerosol_optical_depth", "european_aqi"]
WX_VARS = ["temperature_2m", "relative_humidity_2m", "dew_point_2m", "surface_pressure",
           "wind_speed_10m", "wind_direction_10m", "precipitation", "cloud_cover"]

TIER_AR = {"good": "هوا كويس", "moderate": "متوسط", "sensitive": "وحش لحساسية الصدر",
           "unhealthy": "مستوى غير صحي"}
TIER_LABEL = {"good": "أقل من 15", "moderate": "15 – 25", "sensitive": "25 – 50", "unhealthy": "أكتر من 50"}
AUDIENCES = [("general", "للعامة"), ("asthma", "أصحاب الربو"), ("schools", "المدارس"),
             ("outdoor_workers", "الشغل بره")]

DEFAULT_MODE = "live"
FX = Forecaster("models")
CARD = json.load(open("models/model_card.json"))
METRICS = json.load(open("build/metrics.json"))
ANALYSIS = json.load(open("build/analysis.json"))
AGENT = json.load(open("build/agent_eval.json"))


def fetch_live():
    aq = requests.get("https://air-quality-api.open-meteo.com/v1/air-quality",
                      params=dict(latitude=LAT, longitude=LON, hourly=",".join(AQ_VARS),
                                  past_days=5, forecast_days=2, timezone=TZ), timeout=25)
    aq.raise_for_status()
    wx = requests.get("https://api.open-meteo.com/v1/forecast",
                      params=dict(latitude=LAT, longitude=LON, hourly=",".join(WX_VARS),
                                  past_days=5, forecast_days=2, timezone=TZ), timeout=25)
    wx.raise_for_status()
    a = pd.DataFrame(aq.json()["hourly"])
    w = pd.DataFrame(wx.json()["hourly"])
    for f in (a, w):
        f["time"] = pd.to_datetime(f["time"])
    return a.set_index("time").join(w.set_index("time"), how="inner").sort_index().astype(float)


def fetch_sample():
    df = pd.read_csv("data/sample_hours.csv", index_col=0, parse_dates=True)
    return df.sort_index().astype(float)


def load_frame(mode):
    if mode == "sample":
        return fetch_sample(), "sample"
    try:
        frame = fetch_live()
        if len(frame) < 96:
            raise ValueError("live frame too short")
        return frame, "live"
    except Exception as exc:  # noqa: BLE001
        print(f"[cairoair] live fetch failed ({exc}); falling back to the bundled sample")
        return fetch_sample(), "sample"


def driver_rows(raw, X, win_index, base_mean):
    """Local sensitivity: replace one feature with its 30-day median and see how
    the 24-hour mean forecast moves. This is a what-if, not a SHAP value."""
    hist = X.loc[raw.index.max() - pd.Timedelta(days=30):]
    specs = [("pm2_5", "تركيز PM2.5 دلوقتي"),
             ("dust", "الأتربة (dust)"),
             ("wind_speed_10m", "سرعة الرياح دلوقتي"),
             ("fut_wind_speed", "سرعة الرياح بكرة"),
             ("relative_humidity_2m", "الرطوبة")]
    rows = []
    for feat, label in specs:
        if feat not in X.columns:
            continue
        alt = X.loc[win_index].copy()
        med = float(hist[feat].median())
        alt[feat] = med
        new_mean = float(np.mean(FX.predict_features(alt)["yhat"]))
        rows.append({"label": label, "delta": round(new_mean - base_mean, 2),
                     "value": round(float(X.loc[win_index, feat].mean()), 1),
                     "median": round(med, 1)})
    rows.sort(key=lambda r: -abs(r["delta"]))
    return rows


def limits_payload():
    a50 = METRICS["alerts"]["50"]
    dec = [m for m in ANALYSIS["monthly"] if m["month"] == "2026-12"][0]
    return [
        {"title": "الذروة الصعبة",
         "text": f"الأيام اللي فوق 50 ميكروجرام بيتوقعها النموذج بنسبة "
                 f"{a50['central']['recall']*100:.0f}% بس. التوقع هنا أقوى في الأيام العادية."},
        {"title": "عواصف ترابية",
         "text": "أكبر عشرة أخطاء في السنة كلها كانت أيام تراب. النموذج يشوف التراب الموجود دلوقتي، "
                 "مش اللي جاي مع الريح."},
        {"title": "تغير المناخ الموسمي",
         "text": f"ديسمبر 2026 كان أغلى شهر في السجل (متوسط {dec['obs_mean']:.1f}) والنموذج قلّل التوقع "
                 f"بـ{abs(dec['bias']):.1f} في المتوسط. ده تحوّل في النظام، مش خطأ في الكود."},
        {"title": "الطقس المستقبلي",
         "text": "النموذج اتدرب على طقس الغد الحقيقي، وفي التشغيل بياخده من توقع مجاني. "
                 "يعني الأرقام اللي هنا حد أعلى للدقة، مش وعد بيها."},
    ]


def build_brief(mode):
    raw, actual_mode = load_frame(mode)
    now = pd.Timestamp(datetime.now()).floor("h")
    issue = min(now, raw.index.max() - pd.Timedelta(hours=24))
    preds = FX.predict_frame(raw)
    win = preds[(preds["target_time"] > issue) &
                (preds["target_time"] <= issue + pd.Timedelta(hours=24))]
    if len(win) < 12:
        raise RuntimeError("not enough forecast hours for the 24h window")

    mean = float(win["yhat"].mean())
    lo = float(win["lo80"].mean())
    hi = float(win["hi80"].mean())
    dust = float(raw["dust"].loc[issue - pd.Timedelta(hours=24):issue].max())
    facts = {"issue_time": issue, "mean": mean, "lo": lo, "hi": hi, "dust_max": dust,
             "pm_now": float(raw["pm2_5"].loc[issue])}
    facts["dust_note"] = bool(dust > 150 or hi >= 50)
    tier = ("unhealthy" if mean >= 50 else "sensitive" if mean >= 25 else
            "moderate" if mean >= 15 else "good")
    audiences = ["general"] + (["asthma", "schools"] if tier in ("sensitive", "unhealthy") else []) + \
        (["outdoor_workers"] if tier == "unhealthy" else [])
    if issue.weekday() >= 4 and "schools" in audiences:
        audiences.remove("schools")
    messages = compose(tier, audiences, facts)
    checks = {a: verify(t, facts, tier)[0] for a, t in messages.items()}

    X = add_future_weather(raw, build_features(raw))[FX.features]
    win_index = X.index[(X.index > issue - pd.Timedelta(hours=24)) & (X.index <= issue)]
    win_index = win_index.intersection(X.dropna().index)
    drivers = driver_rows(raw, X, win_index, mean)

    hourly = [{"t": str(t), "yhat": round(float(v), 1), "lo": round(float(a), 1),
               "hi": round(float(b), 1)} for t, v, a, b in
              zip(win["target_time"], win["yhat"], win["lo80"], win["hi80"])]
    return {
        "mode": actual_mode,
        "city": "القاهرة",
        "issue_time": issue.strftime("%Y-%m-%d %H:%M"),
        "date_ar": ["الاتنين","التلات","الأربع","الخميس","الجمعة","السبت","الحد"][win["target_time"].iloc[0].weekday()],
        "tier": tier, "tier_ar": TIER_AR[tier], "tier_label": TIER_LABEL[tier],
        "mean": round(mean, 1), "lo": round(lo, 1), "hi": round(hi, 1),
        "dust_note": facts["dust_note"], "dust_max": round(dust, 1),
        "pm_now": round(facts["pm_now"], 1),
        "hourly": hourly,
        "messages": {a: {"label": dict(AUDIENCES)[a], "text": messages[a], "ok": checks[a]}
                     for a in messages},
        "audiences": [{"key": a, "label": l} for a, l in AUDIENCES],
        "drivers": drivers,
        "limits": limits_payload(),
        "model": {
            "weights": CARD["ensemble_weights"],
            "mae": METRICS["models"]["ensemble"]["MAE"],
            "r2": METRICS["models"]["ensemble"]["R2"],
            "persistence_mae": METRICS["models"]["persistence"]["MAE"],
            "persistence_r2": METRICS["models"]["persistence"]["R2"],
            "daily_mae": METRICS["daily"]["ensemble"]["MAE"],
            "recall25": METRICS["alerts"]["25"]["central"]["recall"],
            "precision25": METRICS["alerts"]["25"]["central"]["precision"],
            "agent_recall": AGENT["recall_25"], "agent_precision": AGENT["precision_25"],
            "test_period": METRICS["test_period"],
        },
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/brief":
            qs = parse_qs(parsed.query)
            mode = qs.get("mode", [DEFAULT_MODE])[0]
            try:
                self._send(200, json.dumps(build_brief(mode), ensure_ascii=False))
            except Exception as exc:  # noqa: BLE001
                self._send(500, json.dumps({"error": str(exc)}, ensure_ascii=False))
            return
        if path in ("/app", "/app/"):
            path = "/mobile/index.html"
        elif path.startswith("/app/"):
            path = "/mobile/" + path[len("/app/"):]
        if path == "/":
            path = "/index.html"
        target = os.path.normpath(os.path.join(STATIC, path.lstrip("/")))
        if not target.startswith(STATIC) or not os.path.isfile(target):
            self._send(404, "not found", "text/plain; charset=utf-8")
            return
        ctype = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".js": "application/javascript; charset=utf-8",
                 ".ttf": "font/ttf", ".svg": "image/svg+xml",
                 ".webmanifest": "application/manifest+json",
                 ".png": "image/png"}.get(os.path.splitext(target)[1],
                                          "application/octet-stream")
        with open(target, "rb") as fh:
            self._send(200, fh.read(), ctype)


def main():
    ap = argparse.ArgumentParser(description="CairoAir web app")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--mode", choices=["live", "sample"], default="live",
                    help="default data source for the UI (live falls back to sample on its own)")
    args = ap.parse_args()
    global DEFAULT_MODE
    DEFAULT_MODE = args.mode
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"CairoAir → http://{args.host}:{args.port}   (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
