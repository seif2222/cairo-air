# Submission kit — ready to paste

## 1. Project name
CairoAir

## 2. Code title
CairoAir: 24-hour PM2.5 forecast for Cairo + Arabic health advisory (PyTorch MLP + GBR ensemble, Open-Meteo data)

## 3. Language
Python

## 4. Description (paste this in the form box)

**CairoAir — توقع تلوث الهوا في القاهرة وتحذير صحي بالعربي**

المشكلة: القاهرة بتتنفس هوى فيه PM2.5 أعلى من حد منظمة الصحة العالمية معظم أيام السنة، والناس بتعرف ده بعد ما تصحى وتلاقي الدنيا عامة، مش قبلها.

اللي عملته: موديل بيتنبأ بمتوسط PM2.5 في القاهرة لـ24 ساعة قدام، وبعد كده بيحوّل الرقم لرسالة صحية بالعامية لكل فئة (الناس العامة، أصحاب الربو، المدارس، الشغل بره). التوقع معاه نطاق 80% (تغطيته المقاسة 0.73 على سنة الاختبار)، وتصنيف بحدود من عندنا (15 / 25 / 50 ميكروجرام/م³) مبنية على حد منظمة الصحة العالمية والأهداف المرحلية كنقاط مرجعية — مش تصنيف رسمي — وشرح للأسباب، وحدود مكتوبة بصراحة.

البيانات: Open-Meteo المجاني — جودة الهوا من CAMS (شبكة 11-45 كم) والطقس من ERA5/IFS. 38,520 ساعة متجمّعة (أغسطس 2022 – ديسمبر 2026) و38,380 ساعة داخلة الموديل، والتنضيف والـfeatures في الكود.

إزاي تشغّله:
```
python3 -m pip install -r requirements.txt
python3 app/server.py        # الداشبورد على http://127.0.0.1:8000
                             # والأب على /app/ — بيتثبّت من قائمة المتصفح
```
مفيش أي مفتاح ولا API مدفوع. الموديل متدرب ومحفوظ في models/mlp_pm25_24h.pth ومحمّل زي ما هو.
ولو عايز تشوف الموديل نفسه بيشتغل من غير أي ملفات: `python3 submission/air_cairo.py` — ملف واحد بيجيب آخر 7 أيام من Open-Meteo ويطبع التوقع والرسالة العربية.

الميزة الأساسية: الرسالة العربية لكل فئة، ومعاها بوابة تحقق بترفض أي رسالة فيها رقم مش جاي من التوقع، أو نص لاتيني زيادة، أو نصيحة مش مطابقة للمستوى.

النتايج (من test محجوز، 355 يوم، وطقس متوقع زي اللي بيشتغل فعلاً): MAE 6.33 ميكروجرام/م³ مقابل 8.18 لطريقة "بكرة زي النهاردة"، وR² 0.529 مقابل 0.185. لو حسبناها بطقس حقيقي مش متاح وقت التوقع بتطلع 5.88 و0.550، ودي الحد المتفائل. على المتوسط اليومي MAE 4.28 وR² 0.654. إنذار عند 25 ميكروجرام: precision 0.76 وrecall 0.79 (F1 0.77) مقابل 0.70. دقة التصنيف 0.735 مقابل 0.648.

الحدود: النطاق 80% تغطيته المقاسة 0.73 مش 0.80. التصنيف "غير صحي" (>50) أضعف من "بكرة زي النهاردة": بيلقط 4 من 19 يوم مقابل 6. جرّبنا هامش أمان +4 ميكروجرام على حد 25، وطلع بيزوّد الإنذارات الكدابة (F1 0.64 مقابل 0.70)، فمش شغالين بيه. والرسالة بتتكتب بقوالب ثابتة مش بموديل لغوي كبير.

---

## 5. Screenshots to attach (in this order)

1. `figs/fig8_app_desktop.png` — the dashboard at desktop width: KPI chips, 24-hour band, audience cards.
2. `figs/fig10_app_reason.png` — the reasoning panel: what is pushing the forecast up, and the limits.
3. `figs/fig9_app_phone.png` — the dashboard at phone width.
4. `build/ui/pwa_standalone.png` — the installable app, full screen at 390 px (live run: 55 µg/m³, top band).
5. `build/ui/pwa_sheet.png` — the app's three screens: today, audiences, why.
6. `build/ui/term_sample.png` — the terminal run on the bundled sample hours (reproducible with one command).

## 6. Numbers used above, and where they come from

All from `build/metrics.json`, which is rebuilt by `src/make_metrics.py` from
the two runs (`build/test_predictions_deployed.csv` and
`build/test_predictions.csv`).

| Claim | Value | Key |
| --- | --- | --- |
| Hourly MAE, ensemble, deployed path | 6.33 µg/m³ | `models.ensemble.MAE` |
| Hourly MAE, persistence | 8.18 | `models.persistence.MAE` |
| Hourly R², ensemble / persistence | 0.529 / 0.185 | `models.ensemble.R2`, `models.persistence.R2` |
| Hourly MAE, observed weather (optimistic bound) | 5.88 | `observed.models.ensemble.MAE` |
| Daily-mean MAE / R² | 4.28 / 0.654 | `daily.ensemble.MAE`, `.R2` |
| Daily-mean MAE, persistence | 5.42 | `daily.ensemble.persistence_MAE` |
| Alert @25 precision / recall / F1 | 0.759 / 0.788 / 0.774 | `alerts.25.central` |
| Alert @25 persistence F1 | 0.702 | `alerts.25.baseline_persistence.f1` |
| Alert @25 with +4 margin (not shipped) | F1 0.643, P 0.481, R 0.971 | `alerts.25.central_plus_margin` |
| Alert @50 recall, forecast / persistence | 0.211 (4 of 19) / 0.316 (6 of 19) | `alerts.50.central`, `.baseline_persistence` |
| Tier accuracy / persistence | 0.735 / 0.648 | `tier_acc` |
| 80% band coverage, deployed / observed | 0.731 / 0.764 | `coverage80`, `observed.coverage80` |
| Hours collected / modelled | 38,520 / 38,380 | `hours` |
