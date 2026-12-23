"""Builds the 7-slide presentation (PPTX) and its PDF render."""
import json
import os
import subprocess

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

M = json.load(open("build/metrics.json"))
A = json.load(open("build/analysis.json"))
D = json.load(open("build/data_audit.json"))
AG = json.load(open("build/agent_eval.json"))
SAMPLE = json.load(open("build/sample_run.json"))
CV = pd.read_csv("build/cv_metrics.csv").groupby("model")[["MAE", "RMSE", "R2"]].mean().round(2)

NAVY = RGBColor(0x1B, 0x2F, 0x45)
ACCENT = RGBColor(0xB3, 0x54, 0x1E)
GREY = RGBColor(0x5A, 0x5A, 0x5A)
LIGHT = RGBColor(0xF4, 0xF1, 0xEC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BODY = "DejaVu Sans"
AR = "Noto Sans Arabic"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def slide():
    s = prs.slides.add_slide(BLANK)
    bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid(); bg.fill.fore_color.rgb = LIGHT; bg.line.fill.background()
    bg.shadow.inherit = False
    return s


def text(s, x, y, w, h, body, size=16, bold=False, color=NAVY, font=BODY, align=PP_ALIGN.LEFT,
         line_spacing=1.15, rtl=False):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    lines = body.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
        run.font.name = font
        if rtl:
            p._pPr.set("rtl", "1")
    return box


def bullets(s, x, y, w, h, items, size=15, color=NAVY, gap=6):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = 1.1
        p.space_after = Pt(gap)
        run = p.add_run()
        run.text = "\u2022  " + it
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run.font.name = BODY
    return box


def kpi(s, x, y, w, h, big, small, big_size=30):
    card = s.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
    card.fill.solid(); card.fill.fore_color.rgb = WHITE
    card.line.color.rgb = RGBColor(0xDD, 0xD6, 0xCB)
    card.shadow.inherit = False
    tf = card.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.12); tf.margin_right = Inches(0.1)
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
    r = p.add_run(); r.text = big
    r.font.size = Pt(big_size); r.font.bold = True; r.font.color.rgb = ACCENT; r.font.name = BODY
    p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.LEFT
    r2 = p2.add_run(); r2.text = small
    r2.font.size = Pt(11); r2.font.color.rgb = GREY; r2.font.name = BODY


def header(s, title, kicker=None):
    bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.12))
    bar.fill.solid(); bar.fill.fore_color.rgb = ACCENT; bar.line.fill.background(); bar.shadow.inherit = False
    if kicker:
        text(s, 0.55, 0.35, 12.2, 0.3, kicker.upper(), size=11, color=ACCENT, bold=True)
    text(s, 0.55, 0.62, 12.2, 0.8, title, size=27, bold=True, color=NAVY)


def footer(s, n):
    text(s, 0.55, 7.05, 8.0, 0.3, "CairoAir · Saif Abozaid · AI for a Better Tomorrow", size=9, color=GREY)
    text(s, 12.2, 7.05, 0.6, 0.3, str(n), size=9, color=GREY, align=PP_ALIGN.RIGHT)


def table(s, x, y, w, headers, rows, col_w=None, size=11):
    shape = s.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w),
                               Inches(0.32 * (len(rows) + 1)))
    tbl = shape.table
    if col_w:
        total = sum(col_w)
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = Emu(int(Inches(w) * cw / total))
    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.text = str(h)
        para = cell.text_frame.paragraphs[0]
        para.runs[0].font.size = Pt(size)
        para.runs[0].font.bold = True
        para.runs[0].font.color.rgb = WHITE
        para.runs[0].font.name = BODY
        cell.fill.solid(); cell.fill.fore_color.rgb = NAVY
    for i, row in enumerate(rows, start=1):
        for j, v in enumerate(row):
            cell = tbl.cell(i, j)
            cell.text = str(v)
            para = cell.text_frame.paragraphs[0]
            para.runs[0].font.size = Pt(size)
            para.runs[0].font.color.rgb = NAVY
            para.runs[0].font.name = BODY
            cell.fill.solid()
            cell.fill.fore_color.rgb = WHITE if i % 2 else RGBColor(0xEC, 0xE7, 0xDF)
    return tbl


# ---------------- slide 1 ----------------
s = slide()
band = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(3.4))
band.fill.solid(); band.fill.fore_color.rgb = NAVY; band.line.fill.background(); band.shadow.inherit = False
text(s, 0.8, 0.9, 11.5, 0.5, "AI FOR A BETTER TOMORROW · WEEKLY CHALLENGE", size=12, color=RGBColor(0xE8, 0xA0, 0x7A), bold=True)
text(s, 0.8, 1.35, 11.5, 1.0, "CairoAir", size=54, bold=True, color=WHITE)
text(s, 0.8, 2.35, 11.5, 0.9, "A 24-hour PM2.5 forecast for Cairo with an Arabic health advisory agent",
     size=20, color=RGBColor(0xD9, 0xE2, 0xEA))
text(s, 0.8, 3.7, 11.5, 0.4, "Saif Abozaid · Egypt · December 2026", size=13, color=GREY)
kpi(s, 0.8, 4.35, 3.7, 1.55, f"−{(1-M['models']['ensemble']['MAE']/M['models']['persistence']['MAE'])*100:.0f}%",
    f"hourly error against the\npersistence baseline (MAE {M['models']['ensemble']['MAE']:.2f} vs {M['models']['persistence']['MAE']:.2f})", 34)
kpi(s, 4.8, 4.35, 3.7, 1.55, f"R² {M['models']['ensemble']['R2']:.2f}",
    f"held-out year, hourly forecast\n(daily means: R² {M['daily']['ensemble']['R2']:.2f})", 34)
kpi(s, 8.8, 4.35, 3.7, 1.55, f"{AG['recall_25']*100:.0f}%",
    "of days above 25 µg/m³ warned\nthe day before (precision 0.77)", 34)
text(s, 0.8, 6.3, 11.6, 0.5, "Free data, free tools, CPU only: Open-Meteo (CAMS + ERA5), scikit-learn, PyTorch. No keys, no accounts, no cost.",
     size=11, color=GREY)

# ---------------- slide 2 ----------------
s = slide()
header(s, "Cairo breathes above the WHO guideline most hours", "the problem")
kpi(s, 0.55, 1.6, 2.4, 1.2, f"{D['pm25_above']['15']:.1f}%", "of hours above 15 µg/m³\n(WHO 24h guideline)", 26)
kpi(s, 3.1, 1.6, 2.4, 1.2, f"{D['pm25_above']['25']:.1f}%", "above 25 µg/m³\n(WHO interim target 4)", 26)
kpi(s, 5.65, 1.6, 2.4, 1.2, f"{D['pm25_above']['50']:.1f}%", "above 50 µg/m³\n(max recorded 202.6)", 26)
text(s, 8.35, 1.65, 4.4, 1.2,
     "38,520 hourly records collected, 38,380 modelled, Aug 2022 – Dec 2026.\nThe missing piece is not measurement. It is translation.",
     size=13, color=GREY)
s.shapes.add_picture("figs/fig1_climatology.png", Inches(0.55), Inches(3.0), width=Inches(7.6))
text(s, 8.35, 3.15, 4.5, 3.4,
     "A number on a dashboard does not tell a parent whether the children should play outside tomorrow, "
     "or tell someone with asthma whether to carry an inhaler.\n\nA 24-hour horizon is the useful unit: "
     "long enough to change a plan, short enough to be specific.", size=14, color=NAVY, line_spacing=1.25)
footer(s, 2)

# ---------------- slide 3 ----------------
s = slide()
header(s, "Two free data feeds, one forecast, one message", "the system")
s.shapes.add_picture("figs/fig7_architecture.png", Inches(0.55), Inches(1.35), width=Inches(9.7))
bullets(s, 0.55, 4.85, 6.0, 2.0, [
    "Air quality: Open-Meteo / CAMS, 11 km European and 45 km global domains, hourly.",
    "Weather: ERA5 reanalysis for history, Open-Meteo forecast for the next day.",
    f"{D['aq_hours']:,} hourly rows, {D['duplicate_timestamps']} duplicate timestamps, 1-hour step.",
], size=13)
bullets(s, 6.85, 4.85, 6.0, 2.0, [
    "Core variables complete; boundary-layer height empty for this point and dropped, not imputed.",
    f"Strictly chronological split: {M['train_rows']:,} training hours, {M['test_rows']:,} test hours.",
    "The test year is read once, after every weight and threshold is frozen.",
], size=13)
footer(s, 3)

# ---------------- slide 4 ----------------
s = slide()
header(s, "A gradient-boosted model with an honest interval", "the model")
bullets(s, 0.55, 1.55, 6.3, 3.2, [
    "57 features: current pollution, 1–72 hour lags and rolling means, weather as a wind vector, season and clock, next-day weather.",
    "HistGradientBoosting (800 trees, early stopping) plus a 128→64 PyTorch MLP, averaged 0.3 / 0.7 — chosen on validation.",
    "Two quantile models (0.1 / 0.9) with split-conformal offsets, so the 80% interval covers 80% on validation and 76% on the test year.",
    "Baselines: persistence, climatology, ridge.",
], size=13)
table(s, 6.95, 1.6, 5.85, ["Model (4-fold CV)", "MAE", "RMSE", "R²"],
      [[m, f"{CV.loc[m,'MAE']:.2f}", f"{CV.loc[m,'RMSE']:.2f}", f"{CV.loc[m,'R2']:.3f}"]
       for m in ["persistence", "climatology", "ridge", "gbr", "mlp", "ensemble"]],
      col_w=[2.6, 1, 1.1, 1], size=12)
text(s, 0.55, 4.75, 6.3, 1.9,
     "The next-day weather block is observed in training. Rebuilding the test year from archived 24-hour "
     "forecasts moves hourly MAE from 5.88 to 6.33 and R² from 0.550 to 0.529, and 6.33 is the number "
     "quoted everywhere. The cost of the weather assumption is measured, not assumed.",
     size=11.5, color=GREY, line_spacing=1.2)
text(s, 6.95, 4.05, 5.85, 1.2, "Model selection used four rolling six-month windows, each trained only on the past.",
     size=11, color=GREY)
s.shapes.add_picture("figs/fig4_models.png", Inches(6.95), Inches(4.55), width=Inches(5.85))
footer(s, 4)

# ---------------- slide 5 ----------------
s = slide()
header(s, "Held-out year: the deployed forecast beats persistence", "results")
s.shapes.add_picture("figs/fig2_test_series.png", Inches(0.55), Inches(1.5), width=Inches(7.35))
table(s, 8.15, 1.55, 4.65, ["Hourly, 2026", "MAE", "R²"],
      [[m, f"{M['models'][m]['MAE']:.2f}", f"{M['models'][m]['R2']:.3f}"]
       for m in ["persistence", "gbr", "mlp", "ensemble"]], col_w=[2.2, 1, 1], size=11)
text(s, 8.15, 3.35, 4.65, 0.5,
     f"Daily means: MAE {M['daily']['ensemble']['MAE']:.2f} vs {M['daily']['ensemble']['persistence_MAE']:.2f} "
     f"(persistence), R² {M['daily']['ensemble']['R2']:.2f}.", size=11, color=GREY)
a25 = M["alerts"]["25"]
table(s, 8.15, 4.0, 4.65, ["Alert ≥25 µg/m³", "P", "R", "F1"],
      [["Persistence rule", f"{a25['baseline_persistence']['precision']:.2f}", f"{a25['baseline_persistence']['recall']:.2f}", f"{a25['baseline_persistence']['f1']:.2f}"],
       ["Forecast", f"{a25['central']['precision']:.2f}", f"{a25['central']['recall']:.2f}", f"{a25['central']['f1']:.2f}"],
       ["+ 4 margin (tested, not shipped)", f"{a25['central_plus_margin']['precision']:.2f}", f"{a25['central_plus_margin']['recall']:.2f}", f"{a25['central_plus_margin']['f1']:.2f}"]],
      col_w=[2.2, 0.8, 0.8, 0.8], size=11)
text(s, 8.15, 5.75, 4.65, 1.4,
     f"{a25['central']['positives']} alert days out of {a25['central']['days']}. The plain forecast rule wins; the "
     "+4 µg/m³ margin was tuned on validation, lifted recall to 0.97 and lost on precision, so it is reported "
     "and not shipped.",
     size=10.5, color=GREY, line_spacing=1.15)
footer(s, 5)

# ---------------- slide 6 ----------------
s = slide()
header(s, "Where it fails, and why that matters for the product", "error analysis")
s.shapes.add_picture("figs/fig3_scatter.png", Inches(0.55), Inches(1.55), height=Inches(4.3))
bullets(s, 5.6, 1.55, 7.2, 4.3, [
    "December 2026 was a regime the model never saw: monthly mean 43.2 µg/m³ against 22.3–34.6 in every earlier December. MAE there 16.3 µg/m³.",
    "The ten worst under-predictions are all dust episodes: PM10 65–287 µg/m³, dust 113–636, and the model predicts a polluted day instead of an extreme one.",
    "Extremes above 50 µg/m³ are mostly missed: the forecast catches 4 of 19 (recall 0.21) while plain persistence catches 6 (0.32).",
    "Importance: current PM2.5 first, then next-day wind speed and direction, then season and hour — ventilation decides the day.",
], size=13)
text(s, 0.55, 6.0, 12.2, 0.9,
     "The response is not a bigger model. It is monitoring: a 7-day error check against persistence and a "
     "30-day drift flag that triggers a retrain, plus a dust-aware model as the next iteration.",
     size=12, color=ACCENT)
footer(s, 6)

# ---------------- slide 7 ----------------
s = slide()
header(s, "The product: one command, two surfaces, and it fits a phone", "the product")
s.shapes.add_picture("figs/fig8_app_desktop.png", Inches(0.45), Inches(1.28), width=Inches(5.55))
s.shapes.add_picture("figs/fig11_app_pwa.png", Inches(6.25), Inches(1.28), width=Inches(6.55))
text(s, 0.45, 5.92, 5.55, 0.35,
     "Dashboard, desktop: KPIs, hourly band, audience cards with status rings, computed reasoning.",
     size=9.5, color=GREY)
text(s, 6.25, 5.92, 6.55, 0.35,
     "Installable app at 390 px: today / audiences / why, bottom tabs, offline copy of the last forecast.",
     size=9.5, color=GREY)
bullets(s, 0.45, 6.35, 12.4, 0.85, [
    "python3 app/server.py serves both; no keys, no build step, the same saved .pth. Install the app from the browser menu.",
    "Arabic RTL with the navigation on the right and numbers kept LTR; tier colours follow our own bands (built on WHO's reference points), never decoration.",
], size=10.5, gap=3)
footer(s, 7)

os.makedirs("slides", exist_ok=True)
out = "slides/CairoAir_slides.pptx"
prs.save(out)
print("saved", out, "slides:", len(prs.slides.__iter__.__self__._sldIdLst))
subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", "slides", out],
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("pdf written")
