# CairoAir

**A 24-hour PM2.5 forecast for Cairo with an Arabic health advisory agent**

Saif Abozaid · Egypt · December 2026 · Entry for the weekly challenge “AI for a Better Tomorrow”


CairoAir forecasts fine particulate matter (PM2.5) 24 hours ahead from free, keyless Open-Meteo data, and turns the forecast into one short Egyptian-Arabic health message per audience. On a held-out year the ensemble cuts the hourly error by 28% against the persistence baseline (MAE 6.33 vs 8.18 µg/m³, R² 0.53 vs 0.18) and flags 79% of the days that actually went above the WHO interim target of 25 µg/m³.


## 1. The problem


![Cairo monthly mean PM2.5. Every month of the record sits above the WHO annual guideline; winter months are the worst and the last month of the record (December 2026) is the worst of all.](../figs/fig1_climatology.png)

*Cairo monthly mean PM2.5. Every month of the record sits above the WHO annual guideline; winter months are the worst and the last month of the record (December 2026) is the worst of all.*



## 2. The idea and the expected impact

- A 24-hour forecast of PM2.5 at hourly resolution, built from the last three days of pollution and weather plus the next day's weather forecast, with a nominal 80% band whose measured coverage on the test year is 0.73.
- An advisory agent that converts the forecast into a short Egyptian-Arabic message for the people it matters to: the general public, asthma and allergy patients, schools, and outdoor workers. Every number in the message is injected from the forecast and checked before the message goes out.

## 3. Data: source, cleaning, splits

- Air quality: air-quality-api.open-meteo.com/v1/air-quality — CAMS atmospheric composition, 11 km European and 45 km global domains, hourly, CAMS global records from August 2022 onward.
- Weather: archive-api.open-meteo.com/v1/archive (ERA5 reanalysis) for the history, and api.open-meteo.com/v1/forecast for the next-day weather at inference time.
- Missing-value audit. All core variables are complete: PM2.5, PM10, NO2, O3, SO2, CO, dust, European AQI and every weather variable have 0 missing hours. Two exceptions: aerosol_optical_depth has 74 missing hours (0.19%) and boundary_layer_height is empty for this point and period (38,520 hours), so it was dropped rather than imputed.
- No gap filling, no interpolation and no smoothing of the target. The 140 dropped hours are the warm-up for the 72-hour lags and the last 24 hours that have no target yet.
- Range check: PM2.5 runs from 6.5 to 202.6 µg/m³, PM10 from 9.4 to 637.7; no negative or impossible values.
- Class/threshold balance was not forced: the target is a continuous concentration, so the alert thresholds are evaluated as they occur (37.2% of hours above 25 µg/m³, 4.3% above 50).

| Split | Period | Hours | Use |
|---|---|---|---|
| Train | 2022-08-04 → 2025-12-31 | 29,866 | fit the models |
| Validation | 2025-07-01 → 2025-12-31 | 4,416 | ensemble weights, interval calibration, alert margin |
| Test | 2026-01-01 → 2026-12-21 | 8,491 | read once, after every choice was frozen |


![The pipeline. Training uses August 2022 to December 2025; the shaded evaluation year is 2026.](../figs/fig7_architecture.png)

*The pipeline. Training uses August 2022 to December 2025; the shaded evaluation year is 2026.*


## 4. The model and why this model

- Gradient boosting: scikit-learn HistGradientBoostingRegressor, 800 iterations, learning rate 0.05, 31 leaves, min_samples_leaf 20, L2 1.0, early stopping on a 12% internal validation slice.
- Neural net: PyTorch MLP 128 → 64 with ReLU and dropout (0.15, 0.10), Huber loss, AdamW, batch 256, early stopping; the shipped model trained for 41 epochs. Saved as models/mlp_pm25_24h.pth.
- Ensemble: 0.3 × GBR + 0.7 × MLP, weights chosen on the 2025-H2 validation period.
- Uncertainty: two extra GBR models trained with quantile loss (0.1 and 0.9), then split-conformal offsets (-1.98 and +0.72 µg/m³) fitted on the validation period, where the band covered 0.80 of the hours. Measured on the test year it covers 0.731 of the hours on the deployed path (0.764 with observed weather), so it runs slightly narrow on unseen data; averaged onto the daily mean it covers 0.86.

## 5. Experiments and results


### 5.1 Baselines and walk-forward comparison


| Model | MAE | RMSE | R² |
|---|---|---|---|
| persistence | 6.69 | 9.91 | 0.120 |
| climatology | 7.91 | 10.25 | -0.010 |
| ridge | 5.85 | 8.31 | 0.370 |
| gbr | 5.86 | 8.27 | 0.370 |
| mlp | 5.38 | 7.77 | 0.460 |
| ensemble | 5.34 | 7.68 | 0.470 |


![Walk-forward comparison over four six-month folds (mean of folds).](../figs/fig4_models.png)

*Walk-forward comparison over four six-month folds (mean of folds).*


### 5.2 The held-out year


| Model | MAE | RMSE | R² | Bias |
|---|---|---|---|---|
| persistence | 8.18 | 14.59 | 0.185 | -0.07 |
| gbr | 6.69 | 11.67 | 0.479 | +0.64 |
| mlp | 6.40 | 11.18 | 0.522 | +0.15 |
| ensemble | 6.33 | 11.10 | 0.529 | +0.30 |


![The held-out year, daily means. The forecast tracks the seasonal swing and the winter episodes; the shaded band is the 80% interval.](../figs/fig2_test_series.png)

*The held-out year, daily means. The forecast tracks the seasonal swing and the winter episodes; the shaded band is the 80% interval.*


![Hourly forecast against observation in 2026, coloured by dust. Points above the diagonal at high concentrations are the dust storms the model under-predicts.](../figs/fig3_scatter.png)

*Hourly forecast against observation in 2026, coloured by dust. Points above the diagonal at high concentrations are the dust storms the model under-predicts.*


### 5.3 The alert layer


| Rule at 24h mean ≥ 25 µg/m³ | Precision | Recall | F1 |
|---|---|---|---|
| Persistence rule (today ≥ 25 → warn) | 0.70 | 0.70 | 0.70 |
| Forecast ≥ 25 | 0.76 | 0.79 | 0.77 |
| Forecast + 4 µg/m³ margin (tested, not shipped) | 0.48 | 0.97 | 0.64 |
| Upper bound of the 80% interval ≥ 25 | 0.41 | 0.98 | 0.58 |


![Alert performance at the 25 µg/m³ threshold, 2026 test year.](../figs/fig5_alerts.png)

*Alert performance at the 25 µg/m³ threshold, 2026 test year.*


| Daily-mean tier | Days observed | Days predicted | Correct | Precision |
|---|---|---|---|---|
| Good | 31 | 1 | 1 | 100% |
| Moderate | 220 | 246 | 194 | 79% |
| Sensitive groups | 85 | 103 | 62 | 60% |
| Unhealthy | 19 | 5 | 4 | 80% |


### 5.4 A negative result worth reporting


## 6. Error analysis


| Month | MAE | Bias | Observed mean |
|---|---|---|---|
| 2026-01 | 11.76 | -1.50 | 36.6 |
| 2026-02 | 10.06 | -3.39 | 32.9 |
| 2026-03 | 8.43 | -0.26 | 25.9 |
| 2026-04 | 5.92 | -1.31 | 24.3 |
| 2026-05 | 3.66 | +2.37 | 17.7 |
| 2026-06 | 3.68 | +3.23 | 16.5 |
| 2026-07 | 2.98 | +1.49 | 18.7 |
| 2026-08 | 2.78 | +1.16 | 19.5 |
| 2026-09 | 3.27 | +2.20 | 17.7 |
| 2026-10 | 4.29 | +2.06 | 19.0 |
| 2026-11 | 6.45 | +0.98 | 23.3 |
| 2026-12 | 16.50 | -5.93 | 42.4 |


| Day | Observed 24h mean | Forecast | PM10 | Dust |
|---|---|---|---|---|
| 2026-02-13 | 79.9 | 39.3 | 287 | 636 |
| 2026-01-27 | 66.2 | 34.3 | 205 | 274 |
| 2026-03-13 | 61.6 | 30.8 | 65 | 113 |
| 2026-02-08 | 57.0 | 30.4 | 114 | 175 |
| 2026-12-11 | 77.9 | 52.5 | 96 | 5 |
| 2026-02-01 | 58.5 | 33.3 | 132 | 177 |


| Feature | ΔMAE (µg/m³) |
|---|---|
| pm2_5 | 1.53 |
| fut_wind_speed | 1.00 |
| fut_wind_u | 0.36 |
| doy_cos | 0.30 |
| fut_press | 0.28 |
| fut_dew | 0.28 |
| hour_cos | 0.27 |
| wind_u | 0.21 |


![Permutation importance on a 2,000-hour sample of the test year.](../figs/fig6_importance.png)

*Permutation importance on a 2,000-hour sample of the test year.*


## 7. The advisory agent

- observe — take the latest hourly frame and confirm it covers the issue time plus 24 hours of weather.
- forecast — call the saved ensemble for the next 24 hours.
- assess — average to a 24-hour mean, classify into a tier (good < 15, moderate 15–25, sensitive groups 25–50, unhealthy ≥ 50 µg/m³), and read the upper bound and the dust level. These boundaries are CairoAir's own: they take WHO's 24-hour guideline value (15 µg/m³) and its interim targets (25, 37.5, 50, 75) as reference points, then draw three lines and name four categories. They are not an official WHO category or a standard air-quality index, and the document says so wherever they appear.
- choose audiences — general public always; asthma and schools from the sensitive tier up; outdoor workers at the unhealthy tier; schools are dropped on the Egyptian weekend.
- compose — build the Egyptian-Arabic message with every number injected from the forecast object.
- verify — the guardrail: every integer in the text must exist in the forecast, the advice sentence must match the tier, no Latin text beyond PM2.5 / N95 / µg/m³, and under 420 characters. If a check fails the message is rejected instead of sent.
- emit — return the messages, the tier and the step trace.

> تنبيه هوا القاهرة — الاتنين 21 ديسمبر  
> متوسط PM2.5 المتوقع خلال 24 ساعة: 42 ميكروجرام/م³، والنطاق المتوقع 22–45.  
> أعلى من المستوى الآمن. اللي عندهم ربو أو حساسية، والأطفال، وكبار السن، والحوامل يقللوا المجهود بره، واقفلوا الشبابيك في ساعات الذروة.


Agent behaviour over the held-out year, one issue per day at 12:00 local (windows run 13:00 to noon the next day, so the day counts differ slightly from section 5.3):


| Metric | Value |
|---|---|
| Days run | 354 |
| Tier mix | moderate: 252, sensitive: 92, unhealthy: 6, good: 4 |
| Days with a warning (sensitive or worse) | 98 |
| Days actually above 25 µg/m³ | 95 |
| Recall at 25 / precision at 25 | 0.79 / 0.77 |
| Days above 50 caught by the unhealthy tier | 4 of 22 |
| Guardrail pass rate | 100% |
| Message length (mean / max) | 238 / 350 characters |
| Messages per day | 1.57 |


## 8. The product: a dashboard and an installable app


### 8.1 The dashboard

- One command: python3 app/server.py serves http://127.0.0.1:8000. It needs only what the model already needs (Python standard library plus numpy, pandas, scikit-learn, torch, requests) and loads models/mlp_pm25_24h.pth with the GBR and quantile models. Nothing is retrained and no number is computed in the browser.
- Arabic and RTL with the sidebar on the right, numbers and units kept left-to-right inside the Arabic text. Dark interface: four KPI chips (current reading, 24-hour mean with the tier chip, peak hour, the day's hourly range), one large hourly chart with the calibrated band and the 15 / 25 / 50 lines, then one card per audience carrying a status ring. The band is labelled with its measured coverage (0.73) rather than a bare 80%, and the daily chip says 'hourly range' because averaging the band onto the daily mean is not a calibrated probability.
- The tier colours are the scale, not decoration: green under 15, amber 15-25, orange 25-50, red above 50. The audience cards share one ring because the air is the same for everyone; what changes is the advice.
- The reasoning panel is computed, not written. For five inputs (current PM2.5, dust, current wind, next-day wind, humidity) the app replaces the value with its 30-day median and re-runs the saved model; the bar is the change in the 24-hour mean forecast. It is a local what-if sensitivity, not a SHAP attribution, and the interface says so.
- The limits panel is generated from the same run artifacts as this document, and a badge states whether the numbers came from a live fetch or from the bundled sample hours.

![The dashboard at desktop width: KPI chips, hourly band, audience cards with status rings and the message for the selected audience.](../figs/fig8_app_desktop.png)

*The dashboard at desktop width: KPI chips, hourly band, audience cards with status rings and the message for the selected audience.*


![The reasoning panel. A negative bar means that input is currently pushing the forecast up.](../figs/fig10_app_reason.png)

*The reasoning panel. A negative bar means that input is currently pushing the forecast up.*


### 8.2 The installable app

- Four screens with a bottom tab bar: today (the number, the tier, the message and a sparkline), the forecast (full chart plus the key hours), the audiences (expandable messages with a copy button) and why (sensitivity bars, the tier rule, the limits).
- A web app manifest with standalone display, an Arabic name and generated icons, plus a service worker that caches the shell and the last good forecast. It installs to a home screen from the browser menu and opens full-screen without an address bar.
- Offline behaviour: the page keeps the last forecast in localStorage and the service worker keeps the last /api/brief response, so a cold open with no network still shows the previous forecast with a clear notice that it is the saved one.
- This is a Progressive Web App. It is not a native Android APK and the entry does not claim to be one: it needs the local server for fresh data and it installs through the browser.

![The app at 390 px: today, audiences (first card expanded) and why, with the bottom tab bar.](../figs/fig11_app_pwa.png)

*The app at 390 px: today, audiences (first card expanded) and why, with the bottom tab bar.*


![The dashboard at 390 px: the advisory moves directly under the forecast.](../figs/fig9_app_phone.png)

*The dashboard at 390 px: the advisory moves directly under the forecast.*


## 9. Deployment plan

- Where it runs: a GitHub Actions scheduled job (free tier) twice a day, 06:00 and 12:00 Africa/Cairo, plus an on-demand run. No server, no GPU, no API key.
- What it does per run: fetch the two Open-Meteo endpoints (5 days back, 2 days forward), build features, run the saved ensemble (about 5 seconds on one CPU core), compose the messages, write a JSON file, and publish it to a static endpoint (GitHub Pages) and a Telegram channel.
- Who receives what: a public channel gets the general message; a second channel or bot for schools and clinics gets the sensitive-groups message; outdoor-worker groups get the unhealthy-tier message. The JSON keeps every number and the model version, so a message can always be traced back to the forecast that produced it.
- Cost and latency: 0 EGP per day, under 10 seconds per run, a few megabytes of artifacts.
- Monitoring: each run appends the forecast and, a day later, the observed value. A weekly job reports 7-day MAE against the persistence baseline and a drift flag (30-day mean PM2.5 outside the training range by more than 30%, or 7-day MAE above 1.3 × the cross-validated MAE). A drift flag triggers a retrain rather than a silent model.
- Retraining: monthly, with the same three commands (cv, select, final), which regenerates every number in this document from scratch.
- Governance: the reference points are WHO's, the boundaries and the category names are CairoAir's own, the text says “forecast” and never “confirmed”, no personal data is collected, no medical advice is given, and the source and model version are printed in every message's metadata. A wrong warning is corrected in the channel the next run.
- Rollout: one neighbourhood channel first for two weeks to measure how many people act on it, then schools and clinics, then a public API for other developers. The first metric to watch is not accuracy but whether the messages are read and forwarded.

## 10. Limitations, stated plainly

- The next-day weather inputs are the 24-hour forecast in the shipped system, and the headline metrics are measured that way (MAE 6.33, R² 0.529). With observed weather the same rows score 5.88 and 0.550, which is the optimistic bound and is labelled as such wherever it appears.
- The extreme tier is worse than persistence: the forecast rule catches 4 of the 19 days above 50 µg/m³ (recall 0.21) while plain persistence catches 6 (recall 0.32). The model has seen only a handful of those days and trees cannot extrapolate.
- The 80% interval is conformalized quantile regression on the hourly values. Its measured coverage on the test year is 0.731 against the 0.80 target (0.764 with observed weather), so it is a little narrower than it claims; averaged onto the daily mean it over-covers at 0.86.
- December 2026 was a regime the model never saw and the error there is 16.5 µg/m³, more than five times the summer error.
- The data are CAMS model fields on a grid, not ground-station measurements; a station comparison is the right next validation step and needs a source of Egyptian station data.
- One city, one point. The pipeline is portable but the model is not validated elsewhere.
- The language layer is templates today. It is accurate, auditable and free, but it cannot vary its phrasing the way an LLM could; the prompt pack is ready for that upgrade and the guardrail is what makes it safe.
- There is no health-outcome evaluation. The claim made here is about warning coverage and forecast error, not about reduced asthma admissions.

## 11. Reproducing this


| Command | What it produces |
|---|---|
| pip install -r requirements.txt | environment (Python 3.10, CPU only) |
| python src/audit.py | build/data_audit.json — the cleaning numbers in section 3 |
| python src/train.py cv | build/cv_metrics.csv — the walk-forward table |
| python src/train.py select | build/selection.json — interval calibration, alert margin |
| python src/train.py final | models/*.pth, *.joblib, build/metrics.json, test predictions |
| python src/analysis.py | build/analysis.json and every figure in this document |
| python src/evaluate_agent.py | build/agent_eval.json — the agent table in section 7 |
| python src/run_model_on_sample.py | offline run on data/sample_hours.csv |
| python src/run_live.py | live run against Open-Meteo, today's advisory |
| python app/server.py | dashboard on http://127.0.0.1:8000 |
| python app/server.py | the app at /app/ (install it from the browser menu) |


## 12. References

- Open-Meteo Air Quality API (CAMS data), https://open-meteo.com/en/docs/air-quality-api
- Open-Meteo Historical Weather API (ERA5), https://open-meteo.com/en/docs/historical-weather-api
- Copernicus Atmosphere Monitoring Service, https://atmosphere.copernicus.eu/
- WHO, Ambient (outdoor) air pollution fact sheet, https://www.who.int/news-room/fact-sheets/detail/ambient-(outdoor)-air-pollution
- WHO global air quality guidelines (2021), https://www.who.int/publications/i/item/9789240034228
- WHO 2021 guideline table (PM2.5 24-hour: interim targets 75 / 50 / 37.5 / 25, guideline 15), https://www.ncbi.nlm.nih.gov/books/NBK574582/table/fm-ch1.tab1/
- scikit-learn, Histogram-based Gradient Boosting, https://scikit-learn.org/stable/modules/ensemble.html#histogram-based-gradient-boosting
- PyTorch, https://pytorch.org/
- Copernicus Climate Data Store (ERA5), https://cds.climate.copernicus.eu/
