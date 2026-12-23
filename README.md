# CairoAir — 24-hour PM2.5 forecast with an Arabic health advisory

## باختصار (بالعربي)

**CairoAir** بيتنبأ بمتوسط تلوث الهوا (PM2.5) في القاهرة لـ24 ساعة قدام، وبعدين بيحوّل الرقم لرسالة صحية بالعامية لكل فئة: الناس العامة، أصحاب الربو، المدارس، والشغل بره.

- الصفحة اللي فتحتها دي **نسخة ثابتة** من آخر تشغيل للموديل، مش حساب مباشر. تاريخ التشغيل مكتوب فوق في الصفحة نفسها.
- تشغيل الموديل نفسه: `python3 app/server.py` وبعدها افتح `http://127.0.0.1:8000` للداشبورد، و`/app/` للتطبيق اللي بيتثبّت على الشاشة الرئيسية.
- ملف واحد من غير أي ملفات تانية: `python3 submission/air_cairo.py` — بيجيب آخر 7 أيام من Open-Meteo ويطبع التوقع والرسالة.
- البيانات: Open-Meteo المجاني (CAMS للهوا، ERA5/IFS للطقس)، 38,520 ساعة متجمّعة و38,380 ساعة داخلة الموديل بعد حذف 140 ساعة على الحدود.
- النتايج على سنة محجوزة، بطقس متوقع زي اللي بيشتغل فعلاً: MAE 6.33 ميكروجرام/م³ مقابل 8.18 لطريقة "بكرة زي النهاردة"، وR² 0.529 مقابل 0.185. لو حسبناها بطقس حقيقي (مش متاح وقت التوقع) بتطلع 5.88 و0.550، ودي بنسميها الحد المتفائل.
- الحدود: التصنيف "غير صحي" (>50) أضعف من طريقة "بكرة زي النهاردة" (بيلقط 4 من 19 يوم، مقابل 6)، والرسالة بتتكتب بقوالب ثابتة مش بموديل لغوي كبير، والنطاق 80% تغطيته المقاسة 0.73 مش 0.80.

A weekly-competition entry ("AI for a Better Tomorrow"). The system forecasts
fine particulate pollution (PM2.5) for Cairo one day ahead from free, keyless
Open-Meteo data, then turns that forecast into a plain Egyptian-Arabic health
message through a small tool-using agent with a numeric guardrail.

Two surfaces ship with it: a dashboard for reading the forecast, and a
phone-first app that installs to a home screen and keeps the last forecast for
offline use. Both run from one local server with no keys.

## Results (held-out year, 1 Jan – 21 Dec 2026, never used in training)

The table is the **deployed path**: the nine next-day weather inputs come from
Open-Meteo's 24-hour-lead forecast, because that is what the system has at issue
time. Same 8,491 hourly rows for every row of the table.

| Model | MAE (µg/m³) | RMSE | R² |
|---|---|---|---|
| Persistence (tomorrow = today) | 8.18 | 14.59 | 0.185 |
| Gradient boosting (GBR) | 6.69 | 11.67 | 0.479 |
| Neural net (MLP, PyTorch) | 6.40 | 11.18 | 0.522 |
| **Ensemble 0.3 GBR + 0.7 MLP** | **6.33** | **11.10** | **0.529** |

With archived **observed** weather instead — the optimistic bound, and not
something the system has at issue time — the same rows give 5.88 / 10.84 /
0.550 for the ensemble. The gap between the two is the measured cost of the
weather assumption, not an estimate.

Daily-mean forecast (355 days): MAE 4.28, R² 0.654, against 5.42 / 0.434 for
persistence. Alert for "24h mean ≥ 25 µg/m³" on the plain rule: P 0.759,
R 0.788, F1 0.774, against 0.702 for the persistence rule.

## Quick start

```bash
pip install -r requirements.txt

python app/server.py            # dashboard on http://127.0.0.1:8000
                                # the app on  http://127.0.0.1:8000/app/
                                # (open it, then "Install app" / "Add to Home Screen")
```

The server loads the saved model (`models/mlp_pm25_24h.pth`, the GBR and the two
quantile models) and calls the free Open-Meteo APIs; nothing is retrained and no
key is needed. `http://127.0.0.1:8000/?mode=sample` serves the bundled sample
hours instead of a live fetch, so the whole thing also works offline.

Other entry points:

```bash
python src/run_model_on_sample.py   # offline: saved .pth + GBR on data/sample_hours.csv
python src/run_live.py              # live Open-Meteo fetch, prints today's advisory
python submission/air_cairo.py      # one self-contained file: fetches the last 7 days
                                    # and prints the forecast + Arabic messages
python -m http.server 8100 -d demo  # the static snapshot used on GitHub Pages
```

## Layout

```
app/server.py             local server for both surfaces (stdlib http.server)
app/static/               dashboard: index.html, styles.css, app.js, fonts
app/static/mobile/        the app: index.html, mobile.css, mobile.js,
                          manifest.webmanifest, sw.js, icons/
demo/                     static snapshot of the dashboard (GitHub Pages)
submission/air_cairo.py   one-file inference: embedded weights, live fetch, advisory
submission/description_ar.md  the form text and the screenshot list
data/sample_hours.csv     216 raw Open-Meteo hours (offline sample)
models/                   trained artifacts: .pth, .joblib, model_card.json
src/features.py           feature pipeline (past air quality plus the next 24 hours of weather)
src/model_io.py           loading + inference
src/train.py              cv / select / final stages (reproduces the numbers)
src/measure_forecast_weather.py  the deployed-vs-observed weather gap
src/make_metrics.py       rebuilds build/metrics.json from the two runs
src/analysis.py           error analysis and figures
src/audit.py              data audit (missing values, ranges, splits)
src/advisory_agent.py     the Arabic advisory agent + guardrail
src/evaluate_agent.py     agent behaviour over the held-out year
src/run_model_on_sample.py  offline demo
src/run_live.py           live demo (Open-Meteo, no key)
prompts/advisory_prompt.md  prompt pack for an LLM language layer
docs/                     documentation (PDF + DOCX)
slides/                   the 7-slide deck (PPTX + PDF)
```

## Data

- Air quality: `https://air-quality-api.open-meteo.com/v1/air-quality` (CAMS,
  Copernicus Atmosphere Monitoring Service, served by Open-Meteo, free, no key).
- Weather: `https://archive-api.open-meteo.com/v1/archive` (ERA5 reanalysis) and
  `https://api.open-meteo.com/v1/forecast` for the next-day weather inputs.
- Archived forecasts, for the deployed-path measurement:
  `https://previous-runs-api.open-meteo.com/v1/forecast` with the
  `*_previous_day1` variables.
- Point: Cairo 30.0444 N, 31.2357 E, Africa/Cairo time.
- Period: 2022-08-01 → 2026-12-22. **38,520 hourly rows collected; 38,380 in the
  modelled frame** after 140 edge hours that cannot carry a 72-hour lag and a
  24-hour-ahead target are dropped.

## Retraining

```bash
python src/train.py cv       # walk-forward comparison, 4 folds
python src/train.py select   # calibrate interval + alert margin on 2025-H2
python src/train.py final    # retrain on everything before 2026, evaluate once
python src/measure_forecast_weather.py   # the deployed-vs-observed gap
python src/make_metrics.py              # rebuild build/metrics.json
```

The cross-validation figures (4 folds, MAE 5.34 for the ensemble) are measured
with observed weather, like the training setup; they are a model-selection
number, not the deployed one.

## The app

`app/static/mobile/` is a Progressive Web App: a web app manifest with
`display: standalone`, generated icons, and a service worker that caches the
shell and the last good `/api/brief` response, so the app opens with no network
and shows the saved forecast with a notice. It installs from the browser menu.
It is not a native Android APK and this project does not claim that it is.

## Honest limits

- The headline numbers use the weather forecast, and the observed-weather
  variant is shown beside them (6.33 vs 5.88 MAE) so the cost of the weather
  assumption is visible. Training itself used observed weather, so a model
  retrained on forecast weather could close part of that gap; that retrain is
  not in this entry.
- Extreme days are the weak spot: the forecast catches 4 of the 19 days above
  50 µg/m³ (recall 0.21, precision 0.80) while plain persistence catches 6
  (recall 0.32). On the worst days this model is not an improvement on
  "tomorrow looks like today".
- A +4 µg/m³ safety margin on the 25 µg/m³ rule was tested and is **not
  shipped**: it was tuned on the validation half-year, where it scored F1 0.545
  against 0.585 for plain persistence, and on the test year it lifts recall to
  0.97 while dropping precision to 0.48 (F1 0.643, below persistence's 0.702).
  The default rule is the plain one.
- The 80% band is conformalized quantile regression on the hourly values. Its
  measured coverage on the test year is 0.731 against the 0.80 target (0.764
  with observed weather); averaged onto the daily mean it over-covers at 0.86.
- December 2026 was a regime the model never saw (monthly mean 43.2 µg/m³
  against 22–35 in earlier Decembers) and error there is high (MAE 16.3).
- The CAMS grid is 11–45 km, not a street-level station; the forecast is for the
  city, not for one street.
- The four tiers are CairoAir's own: boundaries 15 / 25 / 50 µg/m³, drawn from WHO's 24-hour guideline
  value (15) and its interim targets (25, 37.5, 50, 75) as reference points. They are not an official WHO
  category or a standard air-quality index, and the names and colours are ours.
- The advisory is general health guidance built on WHO's reference values, not medical advice. The
  language layer is deterministic templates, not an LLM.
