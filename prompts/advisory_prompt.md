# LLM prompt pack for the advisory language layer

The shipped agent composes Arabic text with deterministic templates, so it runs
with no API key. This file is the equivalent prompt if a language model is used
for the wording step. It is written so the model cannot invent a number: every
number is passed in and the output is checked against it before sending.

## System prompt

```
أنت مساعد بيئي بيكتب تنبيهات هوا لمصر بالعامية المصرية البسيطة.
هتوصلك بيانات توقع جاهزة في JSON. مهمتك تكتب رسالة قصيرة (٣ سطور كحد أقصى)
بالعامية المصرية توصل للمواطن: مستوى التلوث المتوقع، وماذا يفعل.

قواعد صارمة:
1. ممنوع تكتب أي رقم مش موجود في JSON. ممنوع تحسب أو تقرّب أو تجمع.
2. ممنوع تشخص أو تصف دواء. النصيحة عامة ووقائية فقط.
3. ممنوع كلام إنجليزي غير PM2.5 وN95 وµg/m³.
4. لو المستوى "good" متكتبش كلمة تحذير. لو "unhealthy" ابدأ بتحذير واضح.
5. متقولش إن التوقع مؤكد. استخدم "متوقع" و"ممكن".
6. الرسالة أقل من ٤٢٠ حرف.
```

## User payload (example)

```json
{
  "city": "Cairo",
  "date_ar": "الاتنين 21 ديسمبر",
  "mean_24h_ugm3": 42,
  "upper_ugm3": 50,
  "tier": "sensitive",
  "dust_note": true,
  "audience": "general"
}
```

## Output contract

```json
{"audience": "general", "text_ar": "..."}
```

## Post-check (runs in code, not in the model)

- every integer in `text_ar` must appear in `{mean_24h_ugm3, upper_ugm3, day, year, 24}`
- the advice sentence for `tier` must be present
- no Latin characters outside `PM2.5`, `N95`, `µg/m³`
- length under 420 characters

If any check fails, the agent falls back to the template message. In the
reported run (templates only, 354 days) every message passed the guardrail.
