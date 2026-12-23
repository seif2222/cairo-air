# Form fields, in the order the form takes them

Paste each block as-is. Nothing here needs editing except the two links, which
only work once the repo is published.

---

## 1. Project name

```
CairoAir
```

## 2. Code title

```
CairoAir: 24-hour PM2.5 forecast for Cairo + Arabic health advisory (PyTorch MLP + GBR ensemble, Open-Meteo data)
```

## 3. Language

```
Python
```

## 4. Code

Paste the whole of `submission/air_cairo.py` (1,128 lines). It is the real
inference path: the trained weights are embedded in the file, it fetches the
last 7 days from Open-Meteo, and it prints the 24 hourly values, the mean, the
tier and the four Arabic messages. Header notes say exactly what it does and
does not run.

## 5. Repository link

```
https://github.com/seif2222/cairo-air
```

## 6. Live demo link

```
https://seif2222.github.io/cairo-air/
```

## 7. Description

```
CairoAir — توقع تلوث الهوا في القاهرة وتحذير صحي بالعربي

المشكلة: القاهرة بتتنفس هوى فيه PM2.5 أعلى من حد منظمة الصحة العالمية معظم أيام السنة، والناس بتعرف ده بعد ما تصحى وتلاقي الدنيا عامة، مش قبلها.

اللي عملته: موديل بيتنبأ بمتوسط PM2.5 في القاهرة لـ24 ساعة قدام، وبعد كده بيحوّل الرقم لرسالة صحية بالعامية لكل فئة (الناس العامة، أصحاب الربو، المدارس، الشغل بره). التوقع معاه نطاق 80% (تغطيته المقاسة 0.73 على سنة الاختبار)، وتصنيف بحدود من عندنا (15 / 25 / 50 ميكروجرام/م³) مبنية على حد منظمة الصحة العالمية والأهداف المرحلية كنقاط مرجعية — مش تصنيف رسمي — وشرح للأسباب، وحدود مكتوبة بصراحة.

البيانات: Open-Meteo المجاني — جودة الهوا من CAMS (شبكة 11-45 كم) والطقس من ERA5/IFS. 38,520 ساعة متجمّعة (أغسطس 2022 – ديسمبر 2026) و38,380 ساعة داخلة الموديل، والتنضيف والـfeatures في الكود.

إزاي تشغّله:
python3 -m pip install -r requirements.txt
python3 app/server.py        # الداشبورد على http://127.0.0.1:8000
                             # والأب على /app/ — بيتثبّت من قائمة المتصفح

مفيش أي مفتاح ولا API مدفوع. الموديل متدرب ومحفوظ في models/mlp_pm25_24h.pth ومحمّل زي ما هو.
ولو عايز تشوف الموديل نفسه بيشتغل من غير أي ملفات: python3 submission/air_cairo.py — ملف واحد بيجيب آخر 7 أيام من Open-Meteo ويطبع التوقع والرسالة العربية.

الميزة الأساسية: الرسالة العربية لكل فئة، ومعاها بوابة تحقق بترفض أي رسالة فيها رقم مش جاي من التوقع، أو نص لاتيني زيادة، أو نصيحة مش مطابقة للمستوى.

النتايج (من test محجوز، 355 يوم، وطقس متوقع زي اللي بيشتغل فعلاً): MAE 6.33 ميكروجرام/م³ مقابل 8.18 لطريقة "بكرة زي النهاردة"، وR² 0.529 مقابل 0.185. لو حسبناها بطقس حقيقي مش متاح وقت التوقع بتطلع 5.88 و0.550، ودي الحد المتفائل. على المتوسط اليومي MAE 4.28 وR² 0.654. إنذار عند 25 ميكروجرام: precision 0.76 وrecall 0.79 (F1 0.77) مقابل 0.70. دقة التصنيف 0.735 مقابل 0.648.

الحدود: النطاق 80% تغطيته المقاسة 0.73 مش 0.80. التصنيف "غير صحي" (>50) أضعف من "بكرة زي النهاردة": بيلقط 4 من 19 يوم مقابل 6. جرّبنا هامش أمان +4 ميكروجرام على حد 25، وطلع بيزوّد الإنذارات الكدابة (F1 0.64 مقابل 0.70)، فمش شغالين بيه. والرسالة بتتكتب بقوالب ثابتة مش بموديل لغوي كبير.
```

## 8. Media (images, in this order)

1. `figs/fig8_app_desktop.png` — dashboard, desktop
2. `figs/fig10_app_reason.png` — reasoning and limits
3. `figs/fig9_app_phone.png` — dashboard, phone width
4. `build/ui/pwa_standalone.png` — the installable app, full screen
5. `build/ui/pwa_sheet.png` — the app's three screens
6. `build/ui/term_sample.png` — the terminal run on the sample hours

---

## The message to send him with the links (once live)

```
المشروع خلص وجاهز للنشر:

- الكود: https://github.com/seif2222/cairo-air
- الديمو: https://seif2222.github.io/cairo-air/ — بيفتح في المتصفح من غير أي تثبيت

الديمو نسخة ثابتة من آخر تشغيل للموديل، مش حساب مباشر، والتاريخ مكتوب فوق في الصفحة. لو عايز توقع جديد شغّل python3 app/server.py عندك.

وفي الفورم: انسخ من submission/description_ar.md — الاسم، العنوان، اللغة، الوصف بالعربي، وترتيب الصور.
```
