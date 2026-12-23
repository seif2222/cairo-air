"""Renders the real captured output as terminal screenshots and a phone-style card.

Inputs are the actual stdout files and build/live_run.json from the runs; no
number is typed by hand.
"""
import html
import json
import subprocess

SAMPLE = open("/tmp/sample_stdout.txt").read().rstrip("\n")
LIVE = open("/tmp/live_stdout.txt").read().rstrip("\n")
LIVE_JSON = json.load(open("build/live_run.json"))
SAMPLE_JSON = json.load(open("build/sample_run.json"))

TERM_CSS = """
* { box-sizing: border-box; }
body { margin:0; background:#e8e4dc; padding:26px; font-family:'DejaVu Sans', sans-serif; }
.win { border-radius:14px; overflow:hidden; background:#15181d;
       box-shadow:0 14px 40px rgba(20,20,20,.28); }
.bar { background:#23272e; padding:11px 16px; display:flex; align-items:center; gap:7px; }
.dot { width:12px; height:12px; border-radius:50%; }
.title { color:#9aa4b2; font:12.5px 'DejaVu Sans Mono', monospace; margin-left:14px; }
pre { margin:0; padding:16px 20px 22px 20px; color:#d8dee7;
      font:13.2px/1.5 'DejaVu Sans Mono', 'Noto Sans Arabic', monospace;
      white-space:pre-wrap; word-break:break-word; }
.prompt { color:#7fd08a; }
.cmd { color:#e6edf3; }
"""


def terminal_html(text, command, width):
    body = html.escape(text)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{TERM_CSS}
body {{ width:{width}px; }}
</style></head><body>
<div class="win">
  <div class="bar">
    <span class="dot" style="background:#ff5f57"></span>
    <span class="dot" style="background:#febc2e"></span>
    <span class="dot" style="background:#28c840"></span>
    <span class="title">~/aircairo</span>
  </div>
  <pre><span class="prompt">$</span> <span class="cmd">{html.escape(command)}</span>
{body}</pre>
</div></body></html>"""


def card_html(run):
    f = run["forecast"]
    tier_ar = {"good": "هوا كويس", "moderate": "متوسط", "sensitive": "وحش لحساسية الصدر",
               "unhealthy": "مستوى غير صحي"}[run["tier"]]
    tier_color = {"good": "#2E7D5B", "moderate": "#B58B00", "sensitive": "#C25E00",
                  "unhealthy": "#B3261E"}[run["tier"]]
    bubbles = ""
    labels = {"general": "للعامة", "asthma": "أصحاب الربو", "schools": "المدارس",
              "outdoor_workers": "الشغل بره"}
    for key, text in run["messages"].items():
        safe = html.escape(text).replace("\n", "<br>")
        bubbles += f"""
        <div class="row">
          <div class="label">{labels.get(key, key)}</div>
          <div class="bubble">{safe}</div>
        </div>"""
    date_ar = run["messages"]["general"].split("—")[1].split("\n")[0].strip()
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; background:#dcd8d0; font-family:'DejaVu Sans', sans-serif; padding:24px; }}
    .phone {{ width:1000px; background:#F7F4EF; border-radius:38px; overflow:hidden;
              box-shadow:0 18px 50px rgba(0,0,0,.25); border:10px solid #1b1f24; }}
    .head {{ background:#1B2F45; color:#fff; padding:30px 34px 26px 34px; }}
    .brand {{ font-size:22px; letter-spacing:.12em; color:#E8A07A; font-weight:700; }}
    .date {{ font-size:34px; font-weight:700; margin-top:10px; direction:rtl;
             font-family:'Noto Sans Arabic', sans-serif; }}
    .big {{ display:flex; align-items:flex-end; gap:18px; margin-top:18px; }}
    .num {{ font-size:96px; font-weight:700; line-height:.95; }}
    .unit {{ font-size:24px; color:#C7D3DE; padding-bottom:10px; }}
    .sub {{ margin-top:12px; font-size:21px; color:#D9E2EA; direction:rtl;
            font-family:'Noto Sans Arabic', sans-serif; }}
    .chip {{ display:inline-block; margin-top:16px; padding:9px 20px; border-radius:999px;
             font-size:20px; font-weight:700; color:#fff; direction:rtl;
             font-family:'Noto Sans Arabic', sans-serif; }}
    .body {{ padding:22px 26px 26px 26px; }}
    .row {{ margin-bottom:14px; }}
    .label {{ font-size:16px; color:#8A7F70; margin:0 6px 6px 6px; direction:rtl;
              font-family:'Noto Sans Arabic', sans-serif; }}
    .bubble {{ background:#fff; border:1px solid #E2DACE; border-radius:18px; padding:16px 20px;
               font-size:22px; line-height:1.65; color:#1B2F45; direction:rtl; text-align:right;
               font-family:'Noto Sans Arabic', sans-serif; }}
    .foot {{ border-top:1px solid #E2DACE; padding:14px 30px 22px 30px; color:#7A7166; font-size:15px;
             line-height:1.5; }}
    .foot b {{ color:#1B2F45; }}
    </style></head><body>
    <div class="phone">
      <div class="head">
        <div class="brand">CAIROAIR · القاهرة</div>
        <div class="date">{html.escape(date_ar)}</div>
        <div class="big">
          <div class="num">{f['mean']:.0f}</div><div class="unit">µg/m³</div>
        </div>
        <div class="sub">متوسط PM2.5 المتوقع خلال 24 ساعة · ممكن يوصل لـ{f['hi']:.0f}</div>
        <div class="chip" style="background:{tier_color}">{tier_ar}</div>
      </div>
      <div class="body">{bubbles}</div>
      <div class="foot">
        <div style="direction:rtl;text-align:right;font-family:'Noto Sans Arabic',sans-serif;font-size:17px;color:#1B2F45;font-weight:700;">صادر: {html.escape(date_ar)}</div>
        <div style="direction:ltr;text-align:left;margin-top:6px;">
          Issued {html.escape(run['issue_time'])} · Source: Open-Meteo / CAMS ·
          Model: ensemble GBR + MLP · forecast, not a confirmed measurement
        </div>
      </div>
    </div></body></html>"""


def trim(path, pad=26):
    from PIL import Image, ImageChops
    im = Image.open(path).convert("RGB")
    bg = Image.new("RGB", im.size, im.getpixel((0, 0)))
    diff = ImageChops.difference(im, bg)
    box = diff.getbbox()
    if box:
        box = (max(0, box[0] - pad), max(0, box[1] - pad),
               min(im.width, box[2] + pad), min(im.height, box[3] + pad))
        im.crop(box).save(path)
        print("trimmed", path, im.crop(box).size)


def render(html_str, path_html, path_png, width, height):
    open(path_html, "w").write(html_str)
    subprocess.run(["google-chrome", "--headless=new", "--disable-gpu", "--no-sandbox",
                    "--hide-scrollbars", "--force-device-scale-factor=2",
                    f"--window-size={width},{height}",
                    f"--screenshot={path_png}", f"file://{path_html}"],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    trim(path_png)
    print("wrote", path_png)


render(terminal_html(SAMPLE, "python3 src/run_model_on_sample.py", 1450),
       "/tmp/term_sample.html", "build/term_sample.png", 1450, 1000)
render(terminal_html(LIVE, "python3 src/run_live.py", 1450),
       "/tmp/term_live.html", "build/term_live.png", 1450, 1250)
render(card_html(LIVE_JSON), "/tmp/card.html", "build/card_tomorrow.png", 1060, 2050)
