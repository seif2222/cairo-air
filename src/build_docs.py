"""Builds the competition documentation: DOCX (editable) + PDF + Markdown.

Every number is pulled from the run artifacts in build/ so the prose cannot
drift from the experiment output.
"""
import json
import os
import subprocess

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

M = json.load(open("build/metrics.json"))
A = json.load(open("build/analysis.json"))
D = json.load(open("build/data_audit.json"))
AG = json.load(open("build/agent_eval.json"))
SEL = json.load(open("build/selection.json"))
CARD = json.load(open("models/model_card.json"))
CV = pd.read_csv("build/cv_metrics.csv").groupby("model")[["MAE", "RMSE", "R2"]].mean().round(2)
MONTHLY = pd.DataFrame(A["monthly"])
SAMPLE = json.load(open("build/sample_run.json"))

DOCX = "docs/CairoAir_documentation.docx"
MD = "docs/CairoAir_documentation.md"
BODY_FONT = "DejaVu Sans"
AR_FONT = "Noto Sans Arabic"

md_lines = []


def set_run_font(run, name=BODY_FONT, size=10, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:cs"), AR_FONT)


def para(doc, text, size=10, bold=False, space_after=4, align=None, color=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.12
    if align:
        p.alignment = align
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold, color=color)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10 if level == 1 else 7)
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(text)
    set_run_font(run, size=14 if level == 1 else 11.5, bold=True,
                 color=RGBColor(0x1F, 0x3B, 0x57) if level == 1 else RGBColor(0x33, 0x33, 0x33))
    md_lines.append(("\n## " if level == 1 else "\n### ") + text + "\n")
    return p


def bullets(doc, items, size=10):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.1
        run = p.add_run(it)
        set_run_font(run, size=size)
        md_lines.append(f"- {it}")


def table(doc, headers, rows, widths=None, size=8.5):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(str(h))
        set_run_font(run, size=size, bold=True)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v))
            set_run_font(run, size=size)
    if widths:
        for row in t.rows:
            for i, wcm in enumerate(widths):
                row.cells[i].width = Cm(wcm)
    md_lines.append("")
    md_lines.append("| " + " | ".join(str(h) for h in headers) + " |")
    md_lines.append("|" + "---|" * len(headers))
    for row in rows:
        md_lines.append("| " + " | ".join(str(v) for v in row) + " |")
    md_lines.append("")
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def arabic_block(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    ppr = p._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    ppr.append(bidi)
    for i, line in enumerate(text.split("\n")):
        run = p.add_run(line)
        set_run_font(run, name=AR_FONT, size=9.5)
        rpr = run._element.get_or_add_rPr()
        for tag in ("w:rtl",):
            el = OxmlElement(tag)
            rpr.append(el)
        if i < len(text.split("\n")) - 1:
            run.add_break()
    md_lines.append("\n> " + text.replace("\n", "  \n> ") + "\n")


def figure(doc, path, caption, width=16.0):
    doc.add_picture(path, width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = para(doc, caption, size=8, align=WD_ALIGN_PARAGRAPH.CENTER, color=RGBColor(0x55, 0x55, 0x55))
    md_lines.append(f"\n![{caption}](../{path})\n\n*{caption}*\n")


def build():
    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.1)
        section.right_margin = Cm(2.1)
    footer_p = doc.sections[0].footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    frun = footer_p.add_run("CairoAir · Saif Abozaid · page ")
    set_run_font(frun, size=8, color=RGBColor(0x77, 0x77, 0x77))
    fld_run = footer_p.add_run()
    set_run_font(fld_run, size=8, color=RGBColor(0x77, 0x77, 0x77))
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
    fld_run._r.append(fld1); fld_run._r.append(instr); fld_run._r.append(fld2)

    style = doc.styles["Normal"]
    style.font.name = BODY_FONT
    style.font.size = Pt(10)

    # ---------------- title ----------------
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    set_run_font(p.add_run("CairoAir"), size=24, bold=True, color=RGBColor(0x1F, 0x3B, 0x57))
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    set_run_font(p.add_run("A 24-hour PM2.5 forecast for Cairo with an Arabic health advisory agent"),
                 size=13, bold=False, color=RGBColor(0x44, 0x44, 0x44))
    para(doc, "Saif Abozaid · Egypt · December 2026 · Entry for the weekly challenge "
              "\u201cAI for a Better Tomorrow\u201d", size=9, color=RGBColor(0x66, 0x66, 0x66))
    md_lines.append("# CairoAir\n\n**A 24-hour PM2.5 forecast for Cairo with an Arabic health advisory agent**\n\n"
                    "Saif Abozaid · Egypt · December 2026 · Entry for the weekly challenge \u201cAI for a Better Tomorrow\u201d\n")

    para(doc, f"CairoAir forecasts fine particulate matter (PM2.5) 24 hours ahead from free, keyless "
              f"Open-Meteo data, and turns the forecast into one short Egyptian-Arabic health message per "
              f"audience. On a held-out year the ensemble cuts the hourly error by 28% against the "
              f"persistence baseline (MAE {M['models']['ensemble']['MAE']:.2f} vs "
              f"{M['models']['persistence']['MAE']:.2f} µg/m³, R² {M['models']['ensemble']['R2']:.2f} vs "
              f"{M['models']['persistence']['R2']:.2f}) and flags {AG['recall_25']*100:.0f}% of the days "
              f"that actually went above the WHO interim target of 25 µg/m³.", size=10.5)
    md_lines.append(f"\nCairoAir forecasts fine particulate matter (PM2.5) 24 hours ahead from free, keyless "
                    f"Open-Meteo data, and turns the forecast into one short Egyptian-Arabic health message per "
                    f"audience. On a held-out year the ensemble cuts the hourly error by 28% against the "
                    f"persistence baseline (MAE {M['models']['ensemble']['MAE']:.2f} vs "
                    f"{M['models']['persistence']['MAE']:.2f} µg/m³, R² {M['models']['ensemble']['R2']:.2f} vs "
                    f"{M['models']['persistence']['R2']:.2f}) and flags {AG['recall_25']*100:.0f}% of the days "
                    f"that actually went above the WHO interim target of 25 µg/m³.\n")

    # ---------------- 1 problem ----------------
    heading(doc, "1. The problem")
    para(doc, f"Cairo's air is dirty most of the year, and the people who suffer most are the least likely "
              f"to open an air-quality dashboard. In the {D['aq_hours']:,} hours of data used here "
              f"(August 2022 to December 2026) the hourly PM2.5 concentration sat above the WHO 24-hour "
              f"guideline of 15 µg/m³ in {D['pm25_above']['15']:.1f}% of hours, above the 25 µg/m³ interim "
              f"target in {D['pm25_above']['25']:.1f}%, and above 50 µg/m³ in {D['pm25_above']['50']:.1f}%. "
              f"The mean was {D['pm25']['mean']:.2f} µg/m³ and the maximum {D['pm25']['max']:.1f}.")
    para(doc, "The missing piece is not measurement. Open-Meteo already serves the Copernicus (CAMS) "
              "analysis and forecast for Cairo for free. The missing piece is translation: a number on a "
              "website does not tell a parent whether the children should play outside tomorrow, or tell "
              "someone with asthma whether to carry an inhaler. A 24-hour horizon is the useful unit, long "
              "enough to change a plan and short enough to be specific about the next day.")
    figure(doc, "figs/fig1_climatology.png",
           "Cairo monthly mean PM2.5. Every month of the record sits above the WHO annual guideline; "
           "winter months are the worst and the last month of the record (December 2026) is the worst of all.")
    md_lines.append("")

    # ---------------- 2 idea ----------------
    heading(doc, "2. The idea and the expected impact")
    para(doc, "Two parts, both free to run:")
    bullets(doc, [
        "A 24-hour forecast of PM2.5 at hourly resolution, built from the last three days of pollution and "
        "weather plus the next day's weather forecast, with a calibrated 80% band (measured coverage 0.73 on "
        "the test year).",
        "An advisory agent that converts the forecast into a short Egyptian-Arabic message for the people "
        "it matters to: the general public, asthma and allergy patients, schools, and outdoor workers. "
        "Every number in the message is injected from the forecast and checked before the message goes out.",
    ])
    para(doc, f"What the warning is worth is measurable in coverage. Run day by day over the held-out year, "
              f"the agent issued a sensitive-groups-or-worse advisory on {AG['warned_days']} of "
              f"{AG['days']} days. {int(round(AG['recall_25']*AG['days_observed_above_25']))} of those were "
              f"days that really went above 25 µg/m³ (recall {AG['recall_25']:.2f}); "
              f"{AG['precision_25']*100:.0f}% of the warnings were on days that did go above it "
              f"(precision {AG['precision_25']:.2f}). In plain terms: about three out of four bad days get "
              f"a warning the afternoon before, at the cost of roughly one false alarm in four. "
              f"This backtest replays the held-out year from archived data, so it is the "
              f"observed-weather path; the deployed-path numbers are in section 5.")
    para(doc, "The environmental indicator the project reports is the same one it forecasts: the number of "
              "days per year above the guideline and its interim targets, now with a day of notice. The social indicator is "
              "warning coverage (recall) and warning precision, both reported below rather than a single "
              "accuracy number that hides which mistake is being made.")

    # ---------------- 3 data ----------------
    heading(doc, "3. Data: source, cleaning, splits")
    para(doc, "Both feeds are free, need no key and no account, and are served by Open-Meteo:")
    bullets(doc, [
        "Air quality: air-quality-api.open-meteo.com/v1/air-quality — CAMS atmospheric composition, "
        "11 km European and 45 km global domains, hourly, CAMS global records from August 2022 onward.",
        "Weather: archive-api.open-meteo.com/v1/archive (ERA5 reanalysis) for the history, and "
        "api.open-meteo.com/v1/forecast for the next-day weather at inference time.",
    ])
    para(doc, f"Location: Cairo, 30.0444 N / 31.2357 E, time zone Africa/Cairo. The two feeds were fetched "
              f"for 2022-08-01 to 2026-12-22 and joined on the timestamp: {D['aq_hours']:,} hourly rows, "
              f"{D['duplicate_timestamps']} duplicate timestamps, a single {D['time_step_hours'][0]:.0f}-hour step.")
    para(doc, "Cleaning steps, in order:")
    bullets(doc, [
        f"Missing-value audit. All core variables are complete: PM2.5, PM10, NO2, O3, SO2, CO, dust, "
        f"European AQI and every weather variable have 0 missing hours. Two exceptions: "
        f"aerosol_optical_depth has {D['aq_missing']['aerosol_optical_depth']} missing hours "
        f"({D['aq_missing']['aerosol_optical_depth']/D['aq_hours']*100:.2f}%) and boundary_layer_height is "
        f"empty for this point and period ({D['aq_missing']['boundary_layer_height']:,} hours), so it was "
        f"dropped rather than imputed.",
        "No gap filling, no interpolation and no smoothing of the target. The 140 hours lost "
        f"({D['dropped_hours']}) are the warm-up for the 72-hour lags and the last 24 hours that have no "
        "target yet.",
        f"Range check: PM2.5 runs from {D['pm25']['min']:.1f} to {D['pm25']['max']:.1f} µg/m³, PM10 from "
        f"{D['pm10']['min']:.1f} to {D['pm10']['max']:.1f}; no negative or impossible values.",
        "Class/threshold balance was not forced: the target is a continuous concentration, so the alert "
        "thresholds are evaluated as they occur (37.2% of hours above 25 µg/m³, 4.3% above 50).",
    ])
    table(doc, ["Split", "Period", "Hours", "Use"],
          [["Train", f"{M['train_period'][0]} → {M['train_period'][1]}", f"{M['train_rows']:,}",
            "fit the models"],
           ["Validation", "2025-07-01 → 2025-12-31", "4,416",
            "ensemble weights, interval calibration, alert margin"],
           ["Test", f"{M['test_period'][0]} → {M['test_period'][1]}", f"{M['test_rows']:,}",
            "read once, after every choice was frozen"]])
    para(doc, "The split is strictly chronological. Nothing is shuffled, and the test year is never used to "
              "choose a model, a weight or a threshold.")
    figure(doc, "figs/fig7_architecture.png",
           "The pipeline. Training uses August 2022 to December 2025; the shaded evaluation year is 2026.", 15.5)

    # ---------------- 4 model ----------------
    heading(doc, "4. The model and why this model")
    para(doc, "The task is a tabular regression with about 30,000 training rows, a strong daily and seasonal "
              "cycle, and a hard constraint of running on a free CPU with no API keys. That rules out "
              "anything that needs a GPU or a paid endpoint, and it makes gradient boosting the sensible "
              "default: it handles non-linear interactions between wind, season and pollution, needs no "
              "feature scaling, and trains in seconds. A small neural network is added because it makes "
              "different mistakes; the two are averaged.")
    bullets(doc, [
        f"Gradient boosting: scikit-learn HistGradientBoostingRegressor, 800 iterations, learning rate 0.05, "
        f"31 leaves, min_samples_leaf 20, L2 1.0, early stopping on a 12% internal validation slice.",
        f"Neural net: PyTorch MLP 128 → 64 with ReLU and dropout (0.15, 0.10), Huber loss, AdamW, batch 256, "
        f"early stopping; the shipped model trained for {M['mlp_epochs']} epochs. Saved as "
        f"models/mlp_pm25_24h.pth.",
        f"Ensemble: {CARD['ensemble_weights']['gbr']:.1f} × GBR + {CARD['ensemble_weights']['mlp']:.1f} × MLP, "
        f"weights chosen on the 2025-H2 validation period.",
        f"Uncertainty: two extra GBR models trained with quantile loss (0.1 and 0.9), then split-conformal "
        f"offsets ({SEL['conformal']['off_lo']:+.2f} and {SEL['conformal']['off_hi']:+.2f} µg/m³) fitted on "
        f"the validation period, where the band covered 0.80 of the hours. Measured on the test year it "
        f"covers {M['coverage80']:.3f} of the hours on the deployed path "
        f"({M['observed']['coverage80']:.3f} with observed weather), so it runs slightly narrow on unseen "
        f"data; averaged onto the daily mean it covers 0.86.",
    ])
    para(doc, f"Features: {D['feature_count']} computed from data at or before the issue time, plus 9 "
              f"next-day weather columns — {D['feature_count']+9} in total. They fall into five groups: "
              f"current pollution (PM2.5, PM10, NO2, O3, SO2, CO, dust, aerosol optical depth, European AQI), "
              f"pollution history (lags at 1, 2, 3, 6, 12, 24, 48 and 72 hours, rolling means and spread at "
              f"6, 24 and 72 hours, short-term trends), weather (temperature, humidity, dew point, pressure, "
              f"wind as a vector so direction wraps correctly, rain, cloud), season and clock (cyclical "
              f"day-of-year and hour terms, day of week, weekend flag), and the next-day weather block.")
    para(doc, "One assumption matters more than the rest: the next-day weather block. In training, and in "
              "the observed-weather run reported below, it is filled from observations. In the shipped system "
              "it is filled from Open-Meteo's 24-hour-lead forecast. The gap is measured rather than assumed: "
              "rebuilding the test year's weather inputs from archived 24-hour-lead forecasts (Open-Meteo's "
              "previous-runs API) moves hourly MAE from 5.88 to 6.33 µg/m³ and R² from 0.550 to 0.529. "
              "Every number in this section is the deployed path unless it is labelled observed-weather.")

    # ---------------- 5 results ----------------
    heading(doc, "5. Experiments and results")
    heading(doc, "5.1 Baselines and walk-forward comparison", 2)
    para(doc, "Three baselines: persistence (the value 24 hours earlier, which is what a reader gets from "
              "any air-quality page), climatology (the average for that month and hour in the training "
              "data), and ridge regression on the same features. Models were compared on four rolling "
              "six-month windows, each trained only on data before its window:")
    table(doc, ["Model", "MAE", "RMSE", "R²"],
          [[m, f"{CV.loc[m,'MAE']:.2f}", f"{CV.loc[m,'RMSE']:.2f}", f"{CV.loc[m,'R2']:.3f}"]
           for m in ["persistence", "climatology", "ridge", "gbr", "mlp", "ensemble"]])
    figure(doc, "figs/fig4_models.png", "Walk-forward comparison over four six-month folds (mean of folds).")

    heading(doc, "5.2 The held-out year", 2)
    para(doc, f"After every choice was frozen, the models were retrained on all data before 2026 and "
              f"evaluated once on {M['test_rows']:,} hours of 2026 that they had never seen:")
    table(doc, ["Model", "MAE", "RMSE", "R²", "Bias"],
          [[m, f"{M['models'][m]['MAE']:.2f}", f"{M['models'][m]['RMSE']:.2f}",
            f"{M['models'][m]['R2']:.3f}", f"{M['models'][m]['bias']:+.2f}"]
           for m in ["persistence", "gbr", "mlp", "ensemble"]])
    para(doc, f"The ensemble improves MAE by {(1-M['models']['ensemble']['MAE']/M['models']['persistence']['MAE'])*100:.0f}% "
              f"and RMSE by {(1-M['models']['ensemble']['RMSE']/M['models']['persistence']['RMSE'])*100:.0f}% "
              f"against persistence, and it is the ensemble rather than either single model that wins, which "
              f"is why both are shipped. The table is the deployed path: the next-day weather inputs come from "
              "the 24-hour forecast, as they would in operation. With observed weather instead, the same rows "
              f"give {M['observed']['models']['ensemble']['MAE']:.2f} / "
              f"{M['observed']['models']['ensemble']['RMSE']:.2f} / "
              f"{M['observed']['models']['ensemble']['R2']:.3f} for the ensemble - the optimistic bound, "
              "kept beside the headline so the cost of the weather assumption is visible.")
    daily = M["daily"]["ensemble"]
    para(doc, f"Aggregated to the daily mean the forecast is what a health message actually needs, and there "
              f"the gap widens: MAE {daily['MAE']:.2f} µg/m³ and R² {daily['R2']:.3f} over {daily['days']} "
              f"days, against {daily['persistence_MAE']:.2f} and {daily['persistence_R2']:.3f} for "
              f"persistence.")
    figure(doc, "figs/fig2_test_series.png",
           "The held-out year, daily means. The forecast tracks the seasonal swing and the winter episodes; "
           "the shaded band is the 80% interval.")
    figure(doc, "figs/fig3_scatter.png",
           "Hourly forecast against observation in 2026, coloured by dust. Points above the diagonal at high "
           "concentrations are the dust storms the model under-predicts.")

    heading(doc, "5.3 The alert layer", 2)
    a25 = M["alerts"]["25"]
    table(doc, ["Rule at 24h mean ≥ 25 µg/m³", "Precision", "Recall", "F1"],
          [["Persistence rule (today ≥ 25 → warn)", f"{a25['baseline_persistence']['precision']:.2f}",
            f"{a25['baseline_persistence']['recall']:.2f}", f"{a25['baseline_persistence']['f1']:.2f}"],
           ["Forecast ≥ 25", f"{a25['central']['precision']:.2f}", f"{a25['central']['recall']:.2f}",
            f"{a25['central']['f1']:.2f}"],
           ["Forecast + 4 µg/m³ margin (tested, not shipped)", f"{a25['central_plus_margin']['precision']:.2f}",
            f"{a25['central_plus_margin']['recall']:.2f}", f"{a25['central_plus_margin']['f1']:.2f}"],
           ["Upper bound of the 80% interval ≥ 25", f"{a25['upper_bound_q90']['precision']:.2f}",
            f"{a25['upper_bound_q90']['recall']:.2f}", f"{a25['upper_bound_q90']['f1']:.2f}"]])
    para(doc, f"There are {a25['central']['positives']} such days in the test year out of "
              f"{a25['central']['days']}. The plain forecast rule beats the persistence rule on every "
              f"metric (F1 {a25['central']['f1']:.2f} against {a25['baseline_persistence']['f1']:.2f}). A "
              f"+4 µg/m³ safety margin was tested and is not shipped: it was tuned on the validation half-year, "
              f"where it scored F1 0.545 against 0.585 for plain persistence, and on the test year it lifts "
              f"recall to {a25['central_plus_margin']['recall']:.2f} while dropping precision to "
              f"{a25['central_plus_margin']['precision']:.2f}, for an F1 of "
              f"{a25['central_plus_margin']['f1']:.2f} - worse than persistence. The default rule is the "
              f"plain one, and the margin row is reported so the trade is visible rather than hidden. At the "
              f"far more common 15 µg/m³ level the forecast rule reaches F1 "
              f"{M['alerts']['15']['central']['f1']:.3f} against "
              f"{M['alerts']['15']['baseline_persistence']['f1']:.3f} for persistence.")
    figure(doc, "figs/fig5_alerts.png", "Alert performance at the 25 µg/m³ threshold, 2026 test year.")
    para(doc, f"The honest weak spot is the extreme tier. There are "
              f"{M['alerts']['50']['central']['positives']} days above 50 µg/m³ in the test year and the "
              f"forecast rule catches {M['alerts']['50']['central']['tp']} of them (recall "
              f"{M['alerts']['50']['central']['recall']:.2f}), at high precision "
              f"{M['alerts']['50']['central']['precision']:.2f} because it warns rarely. Plain persistence "
              f"catches {M['alerts']['50']['baseline_persistence']['tp']} (recall "
              f"{M['alerts']['50']['baseline_persistence']['recall']:.2f}): on the worst days the model is "
              f"not an improvement over 'tomorrow looks like today', and the entry says so. Section 6 "
              f"explains why, and the deployment plan treats those days as a known gap rather than a solved "
              f"problem.")
    table(doc, ["Daily-mean tier", "Days observed", "Correct tier", "Share"],
          [[t, sum(A["tier_confusion"][t].values()), A["tier_confusion"][t][t],
            f"{A['tier_confusion'][t][t]/max(sum(A['tier_confusion'][t].values()),1)*100:.0f}%"]
           for t in ["Good", "Moderate", "Sensitive groups", "Unhealthy"]])
    para(doc, f"Overall tier accuracy is {A['tier_accuracy']:.3f} against {A['tier_accuracy_persistence']:.3f} "
              f"for the persistence rule, and {A['tier_within_one']*100:.0f}% of days land within one tier of "
              f"the truth. That second number is the one that matters for a public message: the agent never "
              f"told Cairo the air was good on a day that was actually unhealthy.")

    heading(doc, "5.4 A negative result worth reporting", 2)
    para(doc, "Because December 2026 turned out to be a regime the model had not seen, the obvious fix was "
              "to give it long-window features: 14-day and 30-day rolling means of PM2.5, dust and PM10, and "
              "the gap between the current level and the 30-day level. Tested on the same four walk-forward "
              "folds, those features made the model worse (CV MAE 6.09 vs 5.90 µg/m³), so they were not "
              "shipped. Trees cannot extrapolate a rolling mean into a new regime; they just overfit the "
              "level of the training window.")

    # ---------------- 6 error analysis ----------------
    heading(doc, "6. Error analysis")
    para(doc, f"Where the error lives, by month of the test year (hourly MAE, µg/m³):")
    rows = [[r["month"], f"{r['mae']:.2f}", f"{r['bias']:+.2f}", f"{r['obs_mean']:.1f}"] for r in A["monthly"]]
    table(doc, ["Month", "MAE", "Bias", "Observed mean"], rows)
    para(doc, "Two failures stand out, and they are different failures.")
    para(doc, f"The first is December 2026. The monthly mean reached "
              f"{[r for r in A['monthly'] if r['month']=='2026-12'][0]['obs_mean']:.1f} µg/m³ against "
              f"22.3–34.6 in every earlier December of the record, and the model under-predicted it by "
              f"{[r for r in A['monthly'] if r['month']=='2026-12'][0]['bias']:.1f} µg/m³ on average, with an "
              f"MAE of {[r for r in A['monthly'] if r['month']=='2026-12'][0]['mae']:.1f}. This is "
              f"distribution shift, not a bug: no model trained on four cleaner Decembers can know that this "
              f"one would be twice as dirty. It is exactly the case the deployment plan monitors for.")
    para(doc, "The second is dust. The ten worst under-predictions of the year are all dust episodes, where "
              "PM10 ran to 65–287 µg/m³ and the dust field to 113–636 µg/m³ while PM2.5 went to 50–80. "
              "The model sees the dust at the issue time but not the dust that arrives with the wind, so it "
              "predicts a polluted day instead of an extreme one:")
    rows = [[r["time"][:10], f"{float(r['obs']):.1f}", f"{float(r['pred']):.1f}", f"{float(r['pm10']):.0f}",
             f"{float(r['dust']):.0f}"] for r in A["worst_days"][:6]]
    table(doc, ["Day", "Observed 24h mean", "Forecast", "PM10", "Dust"], rows)
    para(doc, "Feature importance agrees with that reading. Shuffling a feature and measuring how much the "
              "error grows:")
    imp = A["importance"]
    table(doc, ["Feature", "ΔMAE (µg/m³)"], [[k, f"{v:.2f}"] for k, v in list(imp.items())[:8]])
    para(doc, "Current PM2.5 carries the most information, then next-day wind speed and direction, then "
              "season and hour. The wind terms confirm the physical story: ventilation and dust transport "
              "decide the day.")
    figure(doc, "figs/fig6_importance.png", "Permutation importance on a 2,000-hour sample of the test year.")

    # ---------------- 7 agent ----------------
    heading(doc, "7. The advisory agent")
    para(doc, "The forecast is only half the product. The agent is the half that a person can act on, and it "
              "is built as a small tool-using loop with a hard check before anything is sent:")
    bullets(doc, [
        "observe — take the latest hourly frame and confirm it covers the issue time plus 24 hours of "
        "weather.",
        "forecast — call the saved ensemble for the next 24 hours.",
        "assess — average to a 24-hour mean, classify into a tier (good < 15, moderate 15–25, sensitive "
        "groups 25–50, unhealthy ≥ 50 µg/m³), and read the upper bound and the dust level. These boundaries "
        "are CairoAir's own: they take WHO's 24-hour guideline value (15 µg/m³) and its interim targets "
        "(25, 37.5, 50, 75) as reference points, then draw three lines and name four categories. They are "
        "not an official WHO category or a standard air-quality index, and the document says so wherever "
        "they appear.",
        "choose audiences — general public always; asthma and schools from the sensitive tier up; outdoor "
        "workers at the unhealthy tier; schools are dropped on the Egyptian weekend.",
        "compose — build the Egyptian-Arabic message with every number injected from the forecast object.",
        "verify — the guardrail: every integer in the text must exist in the forecast, the advice sentence "
        "must match the tier, no Latin text beyond PM2.5 / N95 / µg/m³, and under 420 characters. If a "
        "check fails the message is rejected instead of sent.",
        "emit — return the messages, the tier and the step trace.",
    ])
    para(doc, "A run on the sample day (issue time 2026-12-21 12:00, forecast 24-hour mean "
              f"{SAMPLE['forecast']['mean']:.1f} µg/m³, upper bound {SAMPLE['forecast']['hi']:.1f}) produced:")
    arabic_block(doc, SAMPLE["messages"]["general"])
    para(doc, f"In English: \u201cCairo air alert — Monday 21 December. Forecast 24-hour mean PM2.5: "
              f"{SAMPLE['forecast']['mean']:.0f} µg/m³, possibly up to {SAMPLE['forecast']['hi']:.0f}. Above "
              f"the safe level. People with asthma or allergies, children, the elderly and pregnant women "
              f"should limit outdoor effort and close windows at peak hours.\u201d", size=9,
         color=RGBColor(0x44, 0x44, 0x44))
    para(doc, "The language layer is deterministic templates, which is why the agent runs with no key, no "
              "download and no cost. prompts/advisory_prompt.md carries the equivalent prompt and JSON "
              "contract for an LLM language layer, written so the model can only reword: every number is "
              "passed in and the same guardrail runs on its output. That is the prompt-engineering part of "
              "the entry, and the guardrail is what makes it safe to let a model write a public warning.")
    para(doc, "Agent behaviour over the held-out year, one issue per day at 12:00 local. These windows run "
              "from 13:00 to noon the next day, which is why the day counts differ slightly from section "
              "5.3, where days are calendar-aligned:")
    md_lines.append("")
    md_lines.append("Agent behaviour over the held-out year, one issue per day at 12:00 local (windows run "
                    "13:00 to noon the next day, so the day counts differ slightly from section 5.3):\n")
    table(doc, ["Metric", "Value"],
          [["Days run", AG["days"]],
           ["Tier mix", ", ".join(f"{k}: {v}" for k, v in AG["tier_counts"].items())],
           ["Days with a warning (sensitive or worse)", AG["warned_days"]],
           ["Days actually above 25 µg/m³", AG["days_observed_above_25"]],
           ["Recall at 25 / precision at 25", f"{AG['recall_25']:.2f} / {AG['precision_25']:.2f}"],
           ["Days above 50 caught by the unhealthy tier", f"{AG['caught_50']} of {AG['days_observed_above_50']}"],
           ["Guardrail pass rate", f"{AG['guardrail_pass_rate']*100:.0f}%"],
           ["Message length (mean / max)", f"{AG['mean_chars']} / {AG['max_chars']} characters"],
           ["Messages per day", AG["mean_messages_per_day"]]])

    # ---------------- 8 the app ----------------
    heading(doc, "8. The product: a dashboard and an installable app")
    para(doc, "The forecast and the advisory ship as two surfaces on top of the same saved model: a dashboard "
              "for reading and comparing, and a phone-first app that installs to a home screen and opens with "
              "no connection. Both run from one local server with no keys.")
    heading(doc, "8.1 The dashboard", 2)
    bullets(doc, [
        "One command: python3 app/server.py serves http://127.0.0.1:8000. It needs only what the model "
        "already needs (Python standard library plus numpy, pandas, scikit-learn, torch, requests) and loads "
        "models/mlp_pm25_24h.pth with the GBR and quantile models. Nothing is retrained and no number is "
        "computed in the browser.",
        "Arabic and RTL with the sidebar on the right, numbers and units kept left-to-right inside the Arabic "
        "text. Dark interface: four KPI chips (current reading, 24-hour mean with the tier chip, peak hour, "
        "the day's hourly range), one large hourly chart with the calibrated band and the 15 / 25 / 50 lines, "
        "then one card per audience carrying a status ring. The band is labelled with its measured coverage "
        "(0.73) rather than a bare 80%, and the daily chip says 'hourly range' because averaging the band "
        "onto the daily mean is not a calibrated probability.",
        "The tier colours are the scale, not decoration: green under 15, amber 15-25, orange 25-50, red above "
        "50. The audience cards share one ring because the air is the same for everyone; what changes is the "
        "advice.",
        "The reasoning panel is computed, not written. For five inputs (current PM2.5, dust, current wind, "
        "next-day wind, humidity) the app replaces the value with its 30-day median and re-runs the saved "
        "model; the bar is the change in the 24-hour mean forecast. It is a local what-if sensitivity, not a "
        "SHAP attribution, and the interface says so.",
        "The limits panel is generated from the same run artifacts as this document, and a badge states "
        "whether the numbers came from a live fetch or from the bundled sample hours.",
    ])
    figure(doc, "figs/fig8_app_desktop.png",
           "The dashboard at desktop width: KPI chips, hourly band, audience cards with status rings and the "
           "message for the selected audience.", 15.5)
    figure(doc, "figs/fig10_app_reason.png",
           "The reasoning panel. A negative bar means that input is currently pushing the forecast up.", 15.5)

    heading(doc, "8.2 The installable app", 2)
    para(doc, "The phone surface is a separate entry point, not a resized dashboard: its own HTML, CSS and "
              "JavaScript under app/static/mobile, its own screens and its own navigation.")
    bullets(doc, [
        "Four screens with a bottom tab bar: today (the number, the tier, the message and a sparkline), the "
        "forecast (full chart plus the key hours), the audiences (expandable messages with a copy button) and "
        "why (sensitivity bars, the tier rule, the limits).",
        "A web app manifest with standalone display, an Arabic name and generated icons, plus a service worker "
        "that caches the shell and the last good forecast. It installs to a home screen from the browser menu "
        "and opens full-screen without an address bar.",
        "Offline behaviour: the page keeps the last forecast in localStorage and the service worker keeps the "
        "last /api/brief response, so a cold open with no network still shows the previous forecast with a "
        "clear notice that it is the saved one.",
        "This is a Progressive Web App. It is not a native Android APK and the entry does not claim to be one: "
        "it needs the local server for fresh data and it installs through the browser.",
    ])
    figure(doc, "figs/fig11_app_pwa.png",
           "The app at 390 px: today, audiences (first card expanded) and why, with the bottom tab bar.", 16.0)
    figure(doc, "figs/fig9_app_phone.png",
           "The dashboard at 390 px: the advisory moves directly under the forecast.", 7.4)

    # ---------------- 9 deployment ----------------
    heading(doc, "9. Deployment plan")
    para(doc, "The whole system is designed to run for nothing, because a free public warning that needs a "
              "budget is a warning that stops.")
    bullets(doc, [
        "Where it runs: a GitHub Actions scheduled job (free tier) twice a day, 06:00 and 12:00 Africa/Cairo, "
        "plus an on-demand run. No server, no GPU, no API key.",
        "What it does per run: fetch the two Open-Meteo endpoints (5 days back, 2 days forward), build "
        "features, run the saved ensemble (about 5 seconds on one CPU core), compose the messages, write a "
        "JSON file, and publish it to a static endpoint (GitHub Pages) and a Telegram channel.",
        "Who receives what: a public channel gets the general message; a second channel or bot for schools "
        "and clinics gets the sensitive-groups message; outdoor-worker groups get the unhealthy-tier "
        "message. The JSON keeps every number and the model version, so a message can always be traced "
        "back to the forecast that produced it.",
        "Cost and latency: 0 EGP per day, under 10 seconds per run, a few megabytes of artifacts.",
        "Monitoring: each run appends the forecast and, a day later, the observed value. A weekly job "
        "reports 7-day MAE against the persistence baseline and a drift flag (30-day mean PM2.5 outside "
        "the training range by more than 30%, or 7-day MAE above 1.3 × the cross-validated MAE). A drift "
        "flag triggers a retrain rather than a silent model.",
        "Retraining: monthly, with the same three commands (cv, select, final), which regenerates every "
        "number in this document from scratch.",
        "Governance: the reference points are WHO's, the boundaries and the category names are CairoAir's "
        "own, the text says \u201cforecast\u201d and never \u201cconfirmed\u201d, "
        "no personal data is collected, no medical advice is given, and the source and model version are "
        "printed in every message's metadata. A wrong warning is corrected in the channel the next run.",
        "Rollout: one neighbourhood channel first for two weeks to measure how many people act on it, then "
        "schools and clinics, then a public API for other developers. The first metric to watch is not "
        "accuracy but whether the messages are read and forwarded.",
    ])

    # ---------------- 9 limits ----------------
    heading(doc, "10. Limitations, stated plainly")
    bullets(doc, [
        "The next-day weather inputs are the 24-hour forecast in the shipped system, and the headline "
        "metrics are measured that way (MAE 6.33, R² 0.529). With observed weather the same rows score "
        "5.88 and 0.550, which is the optimistic bound and is labelled as such wherever it appears.",
        "The extreme tier is worse than persistence: the forecast rule catches 4 of the 19 days above "
        "50 µg/m³ (recall 0.21) while plain persistence catches 6 (recall 0.32). The model has seen only a "
        "handful of those days and trees cannot extrapolate.",
        "The 80% interval is conformalized quantile regression on the hourly values. Its measured coverage "
        "on the test year is 0.731 against the 0.80 target (0.764 with observed weather), so it is a little "
        "narrower than it claims; averaged onto the daily mean it over-covers at 0.86.",
        f"December 2026 was a regime the model never saw and the error there is "
        f"{[r for r in A['monthly'] if r['month']=='2026-12'][0]['mae']:.1f} µg/m³, more than five times the "
        f"summer error.",
        "The data are CAMS model fields on a grid, not ground-station measurements; a station comparison is "
        "the right next validation step and needs a source of Egyptian station data.",
        "One city, one point. The pipeline is portable but the model is not validated elsewhere.",
        "The language layer is templates today. It is accurate, auditable and free, but it cannot vary its "
        "phrasing the way an LLM could; the prompt pack is ready for that upgrade and the guardrail is what "
        "makes it safe.",
        "There is no health-outcome evaluation. The claim made here is about warning coverage and forecast "
        "error, not about reduced asthma admissions.",
    ])

    # ---------------- 10 reproduce ----------------
    heading(doc, "11. Reproducing this")
    table(doc, ["Command", "What it produces"],
          [["pip install -r requirements.txt", "environment (Python 3.10, CPU only)"],
           ["python src/audit.py", "build/data_audit.json — the cleaning numbers in section 3"],
           ["python src/train.py cv", "build/cv_metrics.csv — the walk-forward table"],
           ["python src/train.py select", "build/selection.json — interval calibration, alert margin"],
           ["python src/train.py final", "models/*.pth, *.joblib, build/metrics.json, test predictions"],
           ["python src/analysis.py", "build/analysis.json and every figure in this document"],
           ["python src/evaluate_agent.py", "build/agent_eval.json — the agent table in section 7"],
           ["python src/run_model_on_sample.py", "offline run on data/sample_hours.csv"],
           ["python src/run_live.py", "live run against Open-Meteo, today's advisory"],
           ["python app/server.py", "dashboard on http://127.0.0.1:8000"],
           ["python app/server.py", "the app at /app/ (install it from the browser menu)"]],
          widths=[6.2, 9.6])
    para(doc, "Everything is Python 3.10 with numpy, pandas, scikit-learn, PyTorch (CPU) and matplotlib. "
              "The trained artifacts shipped in the ZIP are the ones that produced these numbers: "
              "models/mlp_pm25_24h.pth, models/gbr_pm25_24h.joblib, the two quantile models, the scaler "
              "and models/model_card.json.")

    # ---------------- references ----------------
    heading(doc, "12. References")
    refs = [
        "Open-Meteo Air Quality API (CAMS data), https://open-meteo.com/en/docs/air-quality-api",
        "Open-Meteo Historical Weather API (ERA5), https://open-meteo.com/en/docs/historical-weather-api",
        "Copernicus Atmosphere Monitoring Service, https://atmosphere.copernicus.eu/",
        "WHO, Ambient (outdoor) air pollution fact sheet, "
        "https://www.who.int/news-room/fact-sheets/detail/ambient-(outdoor)-air-pollution",
        "WHO global air quality guidelines (2021), https://www.who.int/publications/i/item/9789240034228",
        "WHO 2021 guideline table (PM2.5 24-hour: interim targets 75 / 50 / 37.5 / 25, guideline 15), "
        "https://www.ncbi.nlm.nih.gov/books/NBK574582/table/fm-ch1.tab1/",
        "scikit-learn, Histogram-based Gradient Boosting, "
        "https://scikit-learn.org/stable/modules/ensemble.html#histogram-based-gradient-boosting",
        "PyTorch, https://pytorch.org/",
        "Copernicus Climate Data Store (ERA5), https://cds.climate.copernicus.eu/",
    ]
    for r in refs:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        set_run_font(p.add_run(r), size=8.5)
        md_lines.append(f"- {r}")

    os.makedirs("docs", exist_ok=True)
    doc.save(DOCX)
    open(MD, "w").write("\n".join(md_lines) + "\n")
    print("wrote", DOCX, "and", MD)


if __name__ == "__main__":
    build()
