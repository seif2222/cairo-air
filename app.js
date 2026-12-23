const state = { brief: null, audience: null };

const TIER_COLOR = {
  good: "var(--good)", moderate: "var(--moderate)",
  sensitive: "var(--sensitive)", unhealthy: "var(--unhealthy)",
};
const TIER_WORD = { good: "متابعة", moderate: "متابعة", sensitive: "تنبيه", unhealthy: "تحذير" };
const TIER_HEX = { good: "#35B67A", moderate: "#D8B02E", sensitive: "#E8842F", unhealthy: "#E24B45" };

const $ = (id) => document.getElementById(id);
const fmt = (n, d = 0) => Number(n).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });

async function load(mode) {
  $("bubble").textContent = "بنجيب التوقع…";
  const qs = new URLSearchParams();
  if (mode) qs.set("mode", mode);
  try {
    const data = window.__BRIEF__ || await (await fetch("/api/brief?" + qs.toString())).json();
    if (data.error) throw new Error(data.error);
    state.brief = data;
    render(data);
  } catch (err) {
    $("bubble").textContent = "مش قادر أجيب التوقع دلوقتي: " + err.message;
  }
}

function render(b) {
  const color = TIER_COLOR[b.tier];
  document.documentElement.style.setProperty("--tier", color);

  $("mean").textContent = fmt(b.mean);
  $("range").textContent = `${fmt(b.lo)} – ${fmt(b.hi)}`;
  $("nowVal").textContent = fmt(b.pm_now);
  const peak = b.hourly.reduce((m, h) => Math.max(m, h.yhat), 0);
  $("peak").textContent = fmt(peak);
  $("tierChip").textContent = b.tier_ar;
  $("tierChip").style.background = color;
  $("kpiMean").style.borderColor = color;
  $("issued").textContent = b.issue_time;

  const pill = $("modePill");
  pill.textContent = b.mode === "live" ? "بيانات حية" : "بيانات محفوظة";
  pill.className = "pill" + (b.mode === "live" ? "" : " sample");
  $("modeText").textContent = b.mode === "live" ? "بيانات حية" : "وضع العرض";
  $("modeDot").className = "dot-live" + (b.mode === "live" ? "" : " sample");

  $("scaleValue").textContent = fmt(b.mean);
  $("scaleMarker").style.left = `calc(${(1 - Math.min(b.mean / 80, 1)) * 100}% - 1.5px)`;

  drawChart(b);
  drawAudiences(b);
  drawDrivers(b);
  drawLimits(b);
  drawMetrics(b);

  const wanted = new URLSearchParams(location.search).get("audience");
  selectAudience(b.messages[wanted] ? wanted : Object.keys(b.messages)[0]);
}

function drawChart(b) {
  const W = 900, H = 300, m = { t: 16, r: 46, b: 30, l: 42 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const maxY = Math.max(80, ...b.hourly.map((h) => h.hi)) * 1.05;
  const x = (i) => m.l + (iw * i) / (b.hourly.length - 1);
  const y = (v) => m.t + ih - (Math.max(0, v) / maxY) * ih;

  const band = b.hourly.map((h, i) => `${x(i)},${y(h.hi)}`).join(" ") + " " +
               b.hourly.map((h, i) => `${x(i)},${y(h.lo)}`).reverse().join(" ");
  const line = b.hourly.map((h, i) => `${i ? "L" : "M"}${x(i)},${y(h.yhat)}`).join(" ");

  const ticks = [0, 20, 40, 60, 80].filter((v) => v <= maxY);
  const grid = ticks.map((v) => `<line class="grid-line" x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/>
    <text class="lbl" x="${m.l - 10}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join("");

  const thr = [[15, "#35B67A"], [25, "#E8842F"], [50, "#E24B45"]]
    .filter(([v]) => v <= maxY)
    .map(([v, c]) => `<line class="thr" x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="${c}"/>
      <text class="thr-lbl" x="${W - m.r + 10}" y="${y(v) + 4}" fill="${c}">${v}</text>`).join("");

  const xl = b.hourly.map((h, i) => (i % 4 === 0
    ? `<text class="lbl" x="${x(i)}" y="${H - 8}" text-anchor="middle">${h.t.slice(11, 13)}:00</text>` : "")).join("");

  $("chartBox").innerHTML = `
  <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="توقع PM2.5 لكل ساعة">
    ${grid}${thr}
    <polygon points="${band}" fill="rgba(233,238,245,.10)"/>
    <path d="${line}" fill="none" stroke="#E9EEF5" stroke-width="2.6" stroke-linejoin="round"/>
    ${xl}
  </svg>`;
}

function drawAudiences(b) {
  const C = 2 * Math.PI * 22;
  const frac = Math.min(b.mean / 80, 1);
  const color = TIER_HEX[b.tier];
  const cards = b.audiences.filter((a) => b.messages[a.key]).map((a) => {
    const msg = b.messages[a.key].text;
    const lines = msg.split("\n");
    const excerpt = lines.slice(1).join(" ").slice(0, 90);
    return `<button class="aud-card" data-a="${a.key}" aria-pressed="false" style="--ring:${color}">
      <div class="aud-top">
        <span class="aud-name">${a.label}</span>
        <svg class="ring" viewBox="0 0 54 54" aria-hidden="true">
          <circle class="track" cx="27" cy="27" r="22"></circle>
          <circle class="val" cx="27" cy="27" r="22" stroke="${color}"
                  stroke-dasharray="${(C * frac).toFixed(1)} ${C.toFixed(1)}"></circle>
          <text x="27" y="32" text-anchor="middle" dir="ltr">${fmt(b.mean)}</text>
        </svg>
      </div>
      <span class="aud-status" style="color:${color}">${TIER_WORD[b.tier]}</span>
      <span class="aud-excerpt">${excerpt}…</span>
    </button>`;
  }).join("");
  $("audGrid").innerHTML = cards;
  $("audGrid").querySelectorAll(".aud-card").forEach((c) =>
    c.addEventListener("click", () => selectAudience(c.dataset.a)));
}

function drawDrivers(b) {
  const max = Math.max(...b.drivers.map((d) => Math.abs(d.delta)), 0.1);
  $("drivers").innerHTML = b.drivers.map((d) => {
    const w = Math.max(3, (Math.abs(d.delta) / max) * 100);
    const dir = d.delta < 0 ? "down" : "up";
    const sign = d.delta < 0 ? "−" : "+";
    return `<div class="driver">
      <div class="name">${d.label}</div>
      <div class="bar-wrap"><div class="bar ${dir}" style="width:${w}%"></div></div>
      <div class="val ${dir}" dir="ltr">${sign}${fmt(Math.abs(d.delta), 1)}</div>
    </div>`;
  }).join("");
}

function drawLimits(b) {
  $("limitsBox").innerHTML = b.limits.map((l) =>
    `<div class="limit"><h4>${l.title}</h4><p>${l.text}</p></div>`).join("");
}

function drawMetrics(b) {
  const m = b.model;
  $("metrics").innerHTML = [
    `خطأ النموذج <b>${fmt(m.mae, 2)}</b> مقابل <b>${fmt(m.persistence_mae, 2)}</b> للطريقة الساذجة`,
    `R² <b>${fmt(m.r2, 2)}</b>`,
    `تغطية التحذير <b>${fmt(m.recall25 * 100)}%</b>`,
    `دقة التحذير <b>${fmt(m.precision25 * 100)}%</b>`,
    `اختبار <b>${m.test_period[0]} → ${m.test_period[1]}</b>`,
  ].map((t) => `<span class="metric">${t}</span>`).join("");
}

function selectAudience(key) {
  const b = state.brief;
  if (!b || !b.messages[key]) return;
  state.audience = key;
  $("audGrid").querySelectorAll(".aud-card").forEach((c) =>
    c.setAttribute("aria-pressed", String(c.dataset.a === key)));
  $("bubble").textContent = b.messages[key].text;
  $("detailTitle").textContent = "رسالة " + b.messages[key].label;
  $("copyDone").classList.remove("on");
}

$("copy").addEventListener("click", async () => {
  if (!state.audience || !state.brief) return;
  try {
    await navigator.clipboard.writeText(state.brief.messages[state.audience].text);
    $("copyDone").classList.add("on");
    setTimeout(() => $("copyDone").classList.remove("on"), 1600);
  } catch {
    $("detailSub").textContent = "المتصفح منع النسخ — اختار النص وانسخه يدوي.";
  }
});

$("refresh").addEventListener("click", () => load());

document.querySelectorAll(".nav-item").forEach((a) => a.addEventListener("click", () => {
  document.querySelectorAll(".nav-item").forEach((n) => n.classList.remove("active"));
  a.classList.add("active");
}));

load(new URLSearchParams(location.search).get("mode"));
