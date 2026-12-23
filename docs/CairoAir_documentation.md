Saif Abozaid · Egypt · December 2026 · Entry for the weekly challenge “AI for a Better Tomorrow”

# CairoAir

**A 24-hour PM2.5 forecast for Cairo with an Arabic health advisory agent**

Saif Abozaid · Egypt · December 2026 · Entry for the weekly challenge “AI for a Better Tomorrow”

CairoAir forecasts fine particulate matter (PM2.5) 24 hours ahead from free, keyless Open-Meteo data, and turns the forecast into one short Egyptian-Arabic health message per audience. On a held-out year the ensemble cuts the hourly error by 23% against the persistence baseline (MAE 6.33 vs 8.18 µg/m³, R² 0.53 vs 0.18) and flags 79% of the days that actually went above the WHO interim target of 25 µg/m³.


CairoAir forecasts fine particulate matter (PM2.5) 24 hours ahead from free, keyless Open-Meteo data, and turns the forecast into one short Egyptian-Arabic health message per audience. On a held-out year the ensemble cuts the hourly error by 23% against the persistence baseline (MAE 6.33 vs 8.18 µg/m³, R² 0.53 vs 0.18) and flags 79% of the days that actually went above the WHO interim target of 25 µg/m³.


## 1. The problem

Cairo's air is dirty most of the year, and the people who suffer most are the least likely to open an air-quality dashboard. In the 38,520 hours of data used here (August 2022 to December 2026) the hourly PM2.5 concentration sat at or above the WHO 24-hour guideline of 15 µg/m³ in 85.3% of hours, at or above the 25 µg/m³ interim target in 37.2%, and at or above 50 µg/m³ in 4.3%. Strictly above gives 84.9%, 36.9% and 4.3%: 160 hours sit exactly at 15.0 and 141 exactly at 25.0. These are hourly values compared against the level of a 24-hour guideline, which is a comparison of hourly concentrations with a daily reference level, not a like-for-like test of the guideline. The mean was 24.98 µg/m³ and the maximum 202.6.

The missing piece is not measurement. Open-Meteo already serves the Copernicus (CAMS) analysis and forecast for Cairo for free. The missing piece is translation: a number on a website does not tell a parent whether the children should play outside tomorrow, or tell someone with asthma whether to carry an inhaler. A 24-hour horizon is the useful unit, long enough to change a plan and short enough to be specific about the next day.

Cairo monthly mean PM2.5. Every month of the record sits above the WHO annual guideline; winter months are the worst and the last month of the record (December 2026) is the worst of all.


![Cairo monthly mean PM2.5. Every month of the record sits above the WHO annual guideline; winter months are the worst and the last month of the record (December 2026) is the worst of all.](../figs/fig1_climatology.png)

*Cairo monthly mean PM2.5. Every month of the record sits above the WHO annual guideline; winter months are the worst and the last month of the record (December 2026) is the worst of all.*



## 2. The idea and the expected impact

Two parts, both free to run:

- A 24-hour forecast of PM2.5 at hourly resolution, built from the last three days of pollution and weather plus the next day's weather forecast, with a nominal 80% band whose measured coverage on the test year is 0.73.
- An advisory agent that converts the forecast into a short Egyptian-Arabic message for the people it matters to: the general public, asthma and allergy patients, schools, and outdoor workers. Every number in the message is injected from the forecast and checked before the message goes out.
What the warning is worth is measurable in coverage. Run day by day over the held-out year, the agent issued a sensitive-groups-or-worse advisory on 98 of 354 days. 75 of those were days that really went above 25 µg/m³ (recall 0.79); 76% of the warnings were on days that did go above it (precision 0.77). In plain terms: about three out of four bad days get a warning the afternoon before, at the cost of roughly one false alarm in four. This backtest replays the held-out year from archived data, so it is the observed-weather path; the deployed-path numbers are in section 5.

The environmental indicator the project reports is the same one it forecasts: the number of days per year above the guideline and its interim targets, now with a day of notice. The social indicator is warning coverage (recall) and warning precision, both reported below rather than a single accuracy number that hides which mistake is being made.


## 3. Data: source, cleaning, splits

Both feeds are free, need no key and no account, and are served by Open-Meteo:

- Air quality: air-quality-api.open-meteo.com/v1/air-quality — CAMS atmospheric composition, 11 km European and 45 km global domains, hourly, CAMS global records from August 2022 onward.
- Weather: archive-api.open-meteo.com/v1/archive (ERA5 reanalysis) for the history, and api.open-meteo.com/v1/forecast for the next-day weather at inference time.
Location: Cairo, 30.0444 N / 31.2357 E, time zone Africa/Cairo. The two feeds were fetched for 2022-08-01 to 2026-12-22 and joined on the timestamp: 38,520 hourly rows, 0 duplicate timestamps, a single 1-hour step.

Cleaning steps, in order:

- Missing-value audit. All core variables are complete: PM2.5, PM10, NO2, O3, SO2, CO, dust, European AQI and every weather variable have 0 missing hours. Two exceptions: aerosol_optical_depth has 74 missing hours (0.19%) and boundary_layer_height is empty for this point and period (38,520 hours), so it was dropped rather than imputed.
- No gap filling, no interpolation and no smoothing of the target. The 140 dropped hours are the warm-up for the 72-hour lags and the last 24 hours that have no target yet.
- Range check: PM2.5 runs from 6.5 to 202.6 µg/m³, PM10 from 9.4 to 637.7; no negative or impossible values.
- Class/threshold balance was not forced: the target is a continuous concentration, so the alert thresholds are evaluated as they occur (37.2% of hours at or above 25 µg/m³, 4.3% at or above 50).

| Split | Period | Hours | Use |
|---|---|---|---|
| Fit | 2022-08-04 → 2025-06-30 | 25,450 | fit the models and the quantile models |
| Validation | 2025-07-01 → 2025-12-31 | 4,416 | ensemble weights, band calibration, alert margin |
| Test | 2026-01-01 → 2026-12-21 | 8,514 modelled, 8,491 scored | read once, after every choice was frozen |
| Total | 2022-08-04 → 2026-12-21 | 38,380 | the modelled frame |

The three rows close to the 38,380-hour frame and nothing is counted twice: the validation half-year is carved out of the end of the training period, not added to it, which is why the fit row is 25,450 rather than the 29,866 that a final refit on everything before 2026 uses. The test year contributes 8,514 modelled hours; 8,491 of them are scored on the deployed path because 23 hours have no archived 24-hour-lead forecast to supply the next-day weather inputs.

The split is strictly chronological. Nothing is shuffled, and the test year is never used to choose a model, a weight or a threshold.

The pipeline. Training uses August 2022 to December 2025; the shaded evaluation year is 2026.


![The pipeline. Training uses August 2022 to December 2025; the shaded evaluation year is 2026.](../figs/fig7_architecture.png)

*The pipeline. Training uses August 2022 to December 2025; the shaded evaluation year is 2026.*


## 4. The model and why this model

The task is a tabular regression with about 30,000 training rows, a strong daily and seasonal cycle, and a hard constraint of running on a free CPU with no API keys. That rules out anything that needs a GPU or a paid endpoint, and it makes gradient boosting the sensible default: it handles non-linear interactions between wind, season and pollution, needs no feature scaling, and trains in seconds. A small neural network is added because it makes different mistakes; the two are averaged.

- Gradient boosting: scikit-learn HistGradientBoostingRegressor, 800 iterations, learning rate 0.05, 31 leaves, min_samples_leaf 20, L2 1.0, early stopping on a 12% internal validation slice.
- Neural net: PyTorch MLP 128 → 64 with ReLU and dropout (0.15, 0.10), Huber loss, AdamW, batch 256, early stopping; the shipped model trained for 41 epochs. Saved as models/mlp_pm25_24h.pth.
- Ensemble: 0.3 × GBR + 0.7 × MLP, weights chosen on the 2025-H2 validation period.
- Uncertainty: two extra GBR models trained with quantile loss (0.1 and 0.9), then split-conformal offsets (-1.98 and +0.72 µg/m³) fitted on the validation period, where the band covered 0.80 of the hours. Measured on the test year it covers 0.731 of the hours on the deployed path (0.764 with observed weather), so it runs slightly narrow on unseen data; averaged onto the daily mean it covers 0.86.
Features: 48 computed from data at or before the issue time, plus 9 next-day weather columns — 57 in total. They fall into five groups: current pollution (PM2.5, PM10, NO2, O3, SO2, CO, dust, aerosol optical depth, European AQI), pollution history (lags at 1, 2, 3, 6, 12, 24, 48 and 72 hours, rolling means and spread at 6, 24 and 72 hours, short-term trends), weather (temperature, humidity, dew point, pressure, wind as a vector so direction wraps correctly, rain, cloud), season and clock (cyclical day-of-year and hour terms, day of week, weekend flag), and the next-day weather block.

One assumption matters more than the rest: the next-day weather block. In training, and in the observed-weather run reported below, it is filled from observations. In the shipped system it is filled from Open-Meteo's 24-hour-lead forecast. The gap is measured rather than assumed: rebuilding the test year's weather inputs from archived 24-hour-lead forecasts (Open-Meteo's previous-runs API) moves hourly MAE from 5.88 to 6.33 µg/m³ and R² from 0.550 to 0.529. Every number in this section is the deployed path unless it is labelled observed-weather.


## 5. Experiments and results


### 5.1 Baselines and walk-forward comparison

Three baselines: persistence (the value 24 hours earlier, which is what a reader gets from any air-quality page), climatology (the average for that month and hour in the training data), and ridge regression on the same features. Models were compared on four rolling six-month windows, each trained only on data before its window:


| Model | MAE | RMSE | R² |
|---|---|---|---|
| persistence | 6.69 | 9.91 | 0.120 |
| climatology | 7.91 | 10.25 | -0.010 |
| ridge | 5.85 | 8.31 | 0.370 |
| gbr | 5.86 | 8.27 | 0.370 |
| mlp | 5.38 | 7.77 | 0.460 |
| ensemble | 5.34 | 7.68 | 0.470 |

Walk-forward comparison over four six-month folds (mean of folds).


![Walk-forward comparison over four six-month folds (mean of folds).](../figs/fig4_models.png)

*Walk-forward comparison over four six-month folds (mean of folds).*

One note before reading these numbers: the folds were run with observed weather, the same setup the models were trained in. They are a model-selection comparison. They are not comparable with the deployed figures in 5.2, where the next-day weather comes from the forecast and the ensemble MAE is 6.33.


### 5.2 The held-out year

After every choice was frozen, the models were retrained on all data before 2026 and evaluated once on 8,491 hours of 2026 that they had never seen:


| Model | MAE | RMSE | R² | Bias |
|---|---|---|---|---|
| persistence | 8.18 | 14.59 | 0.185 | -0.07 |
| gbr | 6.69 | 11.67 | 0.479 | +0.64 |
| mlp | 6.40 | 11.18 | 0.522 | +0.15 |
| ensemble | 6.33 | 11.10 | 0.529 | +0.30 |

The ensemble improves MAE by 23% and RMSE by 24% against persistence, and it is the ensemble rather than either single model that wins, which is why both are shipped. The table is the deployed path: the next-day weather inputs come from the 24-hour forecast, as they would in operation. With observed weather instead, the same rows give 5.88 / 10.84 / 0.550 for the ensemble - the optimistic bound, kept beside the headline so the cost of the weather assumption is visible.

Aggregated to the daily mean the forecast is what a health message actually needs, and there the gap widens: MAE 4.28 µg/m³ and R² 0.654 over 355 days, against 5.42 and 0.434 for persistence.

The held-out year, daily means. The forecast tracks the seasonal swing and the winter episodes; the shaded band is the 80% interval.


![The held-out year, daily means. The forecast tracks the seasonal swing and the winter episodes; the shaded band is the 80% interval.](../figs/fig2_test_series.png)

*The held-out year, daily means. The forecast tracks the seasonal swing and the winter episodes; the shaded band is the 80% interval.*

Hourly forecast against observation in 2026, coloured by dust. Points above the diagonal at high concentrations are the dust storms the model under-predicts.


![Hourly forecast against observation in 2026, coloured by dust. Points above the diagonal at high concentrations are the dust storms the model under-predicts.](../figs/fig3_scatter.png)

*Hourly forecast against observation in 2026, coloured by dust. Points above the diagonal at high concentrations are the dust storms the model under-predicts.*


### 5.3 The alert layer


| Rule at 24h mean ≥ 25 µg/m³ | Precision | Recall | F1 |
|---|---|---|---|
| Persistence rule (today ≥ 25 → warn) | 0.70 | 0.70 | 0.70 |
| Forecast ≥ 25 | 0.76 | 0.79 | 0.77 |
| Forecast + 4 µg/m³ margin (tested, not shipped) | 0.48 | 0.97 | 0.64 |
| Upper bound of the 80% interval ≥ 25 | 0.41 | 0.98 | 0.58 |

There are 104 such days in the test year out of 355. The plain forecast rule beats the persistence rule on every metric (F1 0.77 against 0.70). A +4 µg/m³ safety margin was tested and is not shipped: it was tuned on the validation half-year, where it scored F1 0.545 against 0.585 for plain persistence, and on the test year it lifts recall to 0.97 while dropping precision to 0.48, for an F1 of 0.64 - worse than persistence. The default rule is the plain one, and the margin row is reported so the trade is visible rather than hidden. At the far more common 15 µg/m³ level the forecast rule reaches F1 0.956 against 0.929 for persistence.

Alert performance at the 25 µg/m³ threshold, 2026 test year.


![Alert performance at the 25 µg/m³ threshold, 2026 test year.](../figs/fig5_alerts.png)

*Alert performance at the 25 µg/m³ threshold, 2026 test year.*

The honest weak spot is the extreme tier. There are 19 days above 50 µg/m³ in the test year and the forecast rule catches 4 of them (recall 0.21), at high precision 0.80 because it warns rarely. Plain persistence catches 6 (recall 0.32): on the worst days the model is not an improvement over 'tomorrow looks like today', and the entry says so. Section 6 explains why, and the deployment plan treats those days as a known gap rather than a solved problem.


| Daily-mean tier | Days observed | Days predicted | Correct | Precision |
|---|---|---|---|---|
| Good | 31 | 1 | 1 | 100% |
| Moderate | 220 | 246 | 194 | 79% |
| Sensitive groups | 85 | 103 | 62 | 60% |
| Unhealthy | 19 | 5 | 4 | 80% |

Read the last three columns as precision per predicted tier: of the days the model put in a tier, how many belonged there. The observed column is the truth it is being scored against - 31 days really were good, 220 moderate, 85 sensitive-groups and 19 unhealthy - so the model predicted the unhealthy tier on 5 days and was right on 4 of them, and it caught 4 of the 19 days that were actually above 50 µg/m³.

Overall tier accuracy is 0.735 against 0.648 for the persistence rule, and 100% of days land within one tier of the truth. That second number is the one that matters for a public message: the agent never told Cairo the air was good on a day that was actually unhealthy.


### 5.4 A negative result worth reporting

Because December 2026 turned out to be a regime the model had not seen, the obvious fix was to give it long-window features: 14-day and 30-day rolling means of PM2.5, dust and PM10, and the gap between the current level and the 30-day level. Tested on the same four walk-forward folds, those features made the model worse (CV MAE 6.09 vs 5.90 µg/m³), so they were not shipped. Trees cannot extrapolate a rolling mean into a new regime; they just overfit the level of the training window.


## 6. Error analysis

Where the error lives, by month of the test year (hourly MAE, µg/m³):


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

Two failures stand out, and they are different failures.

The first is December 2026. The monthly mean reached 42.4 µg/m³ against 22.3–34.6 in every earlier December of the record, and the model under-predicted it by -5.9 µg/m³ on average, with an MAE of 16.5. This is distribution shift, not a bug: no model trained on four cleaner Decembers can know that this one would be twice as dirty. It is exactly the case the deployment plan monitors for.

The second is dust. Seven of the ten worst under-predictions of the year are dust episodes, and on those days PM10 ran to 65–287 µg/m³ and the dust field to 64–636 µg/m³ while the observed 24-hour mean went to 50–80. The other three are the December regime again, with almost no dust in the air (2–20 µg/m³). The model sees the dust at the issue time but not the dust that arrives with the wind, so on a dust day it predicts a polluted day instead of an extreme one:


| Day | Observed 24h mean | Forecast | PM10 | Dust |
|---|---|---|---|---|
| 2026-02-13 | 79.9 | 39.3 | 287 | 636 |
| 2026-01-27 | 66.2 | 34.3 | 205 | 274 |
| 2026-03-13 | 61.6 | 30.8 | 65 | 113 |
| 2026-02-08 | 57.0 | 30.4 | 114 | 175 |
| 2026-12-11 | 77.9 | 52.5 | 96 | 5 |
| 2026-02-01 | 58.5 | 33.3 | 132 | 177 |

Feature importance agrees with that reading. Shuffling a feature and measuring how much the error grows:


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

Current PM2.5 carries the most information, then next-day wind speed and direction, then season and hour. The wind terms confirm the physical story: ventilation and dust transport decide the day.

Permutation importance on a 2,000-hour sample of the test year.


![Permutation importance on a 2,000-hour sample of the test year.](../figs/fig6_importance.png)

*Permutation importance on a 2,000-hour sample of the test year.*


## 7. The advisory agent

The forecast is only half the product. The agent is the half that a person can act on, and it is built as a small tool-using loop with a hard check before anything is sent:

- observe — take the latest hourly frame and confirm it covers the issue time plus 24 hours of weather.
- forecast — call the saved ensemble for the next 24 hours.
- assess — average to a 24-hour mean, classify into a tier (good < 15, moderate 15–25, sensitive groups 25–50, unhealthy ≥ 50 µg/m³), and read the upper bound and the dust level. These boundaries are CairoAir's own: they take WHO's 24-hour guideline value (15 µg/m³) and its interim targets (25, 37.5, 50, 75) as reference points, then draw three lines and name four categories. They are not an official WHO category or a standard air-quality index, and the document says so wherever they appear.
- choose audiences — general public always; asthma and schools from the sensitive tier up; outdoor workers at the unhealthy tier; schools are dropped on the Egyptian weekend.
- compose — build the Egyptian-Arabic message with every number injected from the forecast object.
- verify — the guardrail: every integer in the text must exist in the forecast, the advice sentence must match the tier, no Latin text beyond PM2.5 / N95 / µg/m³, and under 420 characters. If a check fails the message is rejected instead of sent.
- emit — return the messages, the tier and the step trace.
A run on the sample day (issue time 2026-12-21 12:00, forecast 24-hour mean 41.7 µg/m³, upper bound 45.5) produced:


> تنبيه هوا القاهرة — الاتنين 21 ديسمبر  
> متوسط PM2.5 المتوقع خلال 24 ساعة: 42 ميكروجرام/م³، والنطاق المتوقع 22–45.  
> أعلى من المستوى الآمن. اللي عندهم ربو أو حساسية، والأطفال، وكبار السن، والحوامل يقللوا المجهود بره، واقفلوا الشبابيك في ساعات الذروة.

In English: “Cairo air alert — Monday 21 December. Forecast 24-hour mean PM2.5: 42 µg/m³, possibly up to 45. Above the safe level. People with asthma or allergies, children, the elderly and pregnant women should limit outdoor effort and close windows at peak hours.”

The language layer is deterministic templates, which is why the agent runs with no key, no download and no cost. prompts/advisory_prompt.md carries the equivalent prompt and JSON contract for an LLM language layer, written so the model can only reword: every number is passed in and the same guardrail runs on its output. That is the prompt-engineering part of the entry, and the guardrail is what makes it safe to let a model write a public warning.

Agent behaviour over the held-out year, one issue per day at 12:00 local. These windows run from 13:00 to noon the next day, which is why the day counts differ slightly from section 5.3, where days are calendar-aligned:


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

The forecast and the advisory ship as two surfaces on top of the same saved model: a dashboard for reading and comparing, and a phone-first app that installs to a home screen and opens with no connection. Both run from one local server with no keys.


### 8.1 The dashboard

- One command: python3 app/server.py serves http://127.0.0.1:8000. It needs only what the model already needs (Python standard library plus numpy, pandas, scikit-learn, torch, requests) and loads models/mlp_pm25_24h.pth with the GBR and quantile models. Nothing is retrained and no number is computed in the browser.
- Arabic and RTL with the sidebar on the right, numbers and units kept left-to-right inside the Arabic text. Dark interface: four KPI chips (current reading, 24-hour mean with the tier chip, peak hour, the day's hourly range), one large hourly chart with the nominal 80% band (measured coverage 0.73) and the 15 / 25 / 50 lines, then one card per audience carrying a status ring. The band is labelled with its measured coverage (0.73) rather than a bare 80%, and the daily chip says 'hourly range' because averaging the band onto the daily mean is not a calibrated probability.
- The tier colours are the scale, not decoration: green under 15, amber 15-25, orange 25-50, red above 50. The audience cards share one ring because the air is the same for everyone; what changes is the advice.
- The reasoning panel is computed, not written. For five inputs (current PM2.5, dust, current wind, next-day wind, humidity) the app replaces the value with its 30-day median and re-runs the saved model; the bar is the change in the 24-hour mean forecast. It is a local what-if sensitivity, not a SHAP attribution, and the interface says so.
- The limits panel is generated from the same run artifacts as this document, and a badge states whether the numbers came from a live fetch or from the bundled sample hours.
The dashboard at desktop width: KPI chips, hourly band, audience cards with status rings and the message for the selected audience.


![The dashboard at desktop width: KPI chips, hourly band, audience cards with status rings and the message for the selected audience.](../figs/fig8_app_desktop.png)

*The dashboard at desktop width: KPI chips, hourly band, audience cards with status rings and the message for the selected audience.*

The reasoning panel. A negative bar means that input is currently pushing the forecast up.


![The reasoning panel. A negative bar means that input is currently pushing the forecast up.](../figs/fig10_app_reason.png)

*The reasoning panel. A negative bar means that input is currently pushing the forecast up.*


### 8.2 The installable app

The phone surface is a separate entry point, not a resized dashboard: its own HTML, CSS and JavaScript under app/static/mobile, its own screens and its own navigation.

- Four screens with a bottom tab bar: today (the number, the tier, the message and a sparkline), the forecast (full chart plus the key hours), the audiences (expandable messages with a copy button) and why (sensitivity bars, the tier rule, the limits).
- A web app manifest with standalone display, an Arabic name and generated icons, plus a service worker that caches the shell and the last good forecast. It installs to a home screen from the browser menu and opens full-screen without an address bar.
- Offline behaviour: the page keeps the last forecast in localStorage and the service worker keeps the last /api/brief response, so a cold open with no network still shows the previous forecast with a clear notice that it is the saved one.
- This is a Progressive Web App. It is not a native Android APK and the entry does not claim to be one: it needs the local server for fresh data and it installs through the browser.
The app at 390 px: today, audiences (first card expanded) and why, with the bottom tab bar.


![The app at 390 px: today, audiences (first card expanded) and why, with the bottom tab bar.](../figs/fig11_app_pwa.png)

*The app at 390 px: today, audiences (first card expanded) and why, with the bottom tab bar.*

The dashboard at 390 px: the advisory moves directly under the forecast.


![The dashboard at 390 px: the advisory moves directly under the forecast.](../figs/fig9_app_phone.png)

*The dashboard at 390 px: the advisory moves directly under the forecast.*


## 9. Deployment plan

The whole system is designed to run for nothing, because a free public warning that needs a budget is a warning that stops.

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

Everything is Python 3.10 with numpy, pandas, scikit-learn, PyTorch (CPU) and matplotlib. The trained artifacts shipped in the ZIP are the ones that produced these numbers: models/mlp_pm25_24h.pth, models/gbr_pm25_24h.joblib, the two quantile models, the scaler and models/model_card.json.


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
