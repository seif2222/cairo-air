const $ = (id) => document.getElementById(id);
const fmt = (n, d = 0) => Number(n).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const TIER_HEX = { good: "#35B67A", moderate: "#D8B02E", sensitive: "#E8842F", unhealthy: "#E24B45" };
const CACHE_KEY = "cairoair.lastBrief";
let brief = null;

function setTab(name) {
  document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("active", s.id === "s-" + name));
  document.querySelectorAll(".tab").forEach((t) => {
    const on = t.dataset.screen === name;
    t.classList.toggle("active", on);
    t.setAttribute("aria-selected", String(on));
  });
  window.scrollTo(0, 0);
  history.replaceState(null, "", "#" + name);
}

document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => setTab(t.dataset.screen)));

// deep link: /app/#why opens that screen
(function () {
  const want = (location.hash || "").replace("#", "");
  if (want && document.getElementById("s-" + want)) setTab(want);
})();

async function getBrief() {
  try {
    const res = await fetch("/api/brief", { cache: "no-store" });
    if (!res.ok) throw new Error("http " + res.status);
    const data = await res.json();
    if (data.error) throw new Error(data.error);
    localStorage.setItem(CACHE_KEY, JSON.stringify(data));
    $("offline").classList.remove("on");
    return data;
  } catch (err) {
    const cached = localStorage.getItem(CACHE_KEY);
    if (cached) {
      $("offline").classList.add("on");
      return JSON.parse(cached);
    }
    throw err;
  }
}

function render(b) {
  const color = TIER_HEX[b.tier];
  document.documentElement.style.setProperty("--tier", color);
  $("date").textContent = "صادر " + b.issue_time + " · " + b.city;
  $("mean").textContent = fmt(b.mean);
  $("range").textContent = `${fmt(b.lo)} – ${fmt(b.hi)}`;
  $("tierChip").textContent = b.tier_ar;
  $("nowVal").textContent = fmt(b.pm_now);
  $("peak").textContent = fmt(b.hourly.reduce((m, h) => Math.max(m, h.yhat), 0));
  $("issued").textContent = b.issue_time;
  const mode = $("mode");
  mode.textContent = b.mode === "live" ? "بيانات حية" : "بيانات محفوظة";
  mode.className = "mode" + (b.mode === "live" ? "" : " sample");

  drawMini(b);
  drawChart(b);
  drawHours(b);
  drawAudiences(b);
  drawDrivers(b);
  $("limits").innerHTML = b.limits.map((l) =>
    `<div class="limit"><h3>${l.title}</h3><p>${l.text}</p></div>`).join("");

  const first = Object.keys(b.messages)[0];
  $("todayMsgTitle").textContent = "رسالة " + b.messages[generalKey(b)].label;
  $("todayMsg").textContent = b.messages[generalKey(b)].text;
}

function generalKey(b) {
  return b.messages.general ? "general" : Object.keys(b.messages)[0];
}

function drawMini(b) {
  const W = 340, H = 96, m = 6;
  const vals = b.hourly.map((h) => h.yhat);
  const max = Math.max(...b.hourly.map((h) => h.hi), 40);
  const x = (i) => m + ((W - 2 * m) * i) / (vals.length - 1);
  const y = (v) => H - m - ((v / max) * (H - 2 * m));
  const line = vals.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const band = b.hourly.map((h, i) => `${x(i).toFixed(1)},${y(h.hi).toFixed(1)}`).join(" ") + " " +
               b.hourly.map((h, i) => `${x(i).toFixed(1)},${y(h.lo).toFixed(1)}`).reverse().join(" ");
  $("miniChart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">
    <polygon points="${band}" fill="rgba(233,238,245,.10)"/>
    <path d="${line}" fill="none" stroke="#E9EEF5" stroke-width="2" stroke-linejoin="round"/>
  </svg>`;
}

function drawChart(b) {
  const W = 340, H = 210, m = { t: 10, r: 26, b: 24, l: 26 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const maxY = Math.max(80, ...b.hourly.map((h) => h.hi)) * 1.05;
  const x = (i) => m.l + (iw * i) / (b.hourly.length - 1);
  const y = (v) => m.t + ih - (Math.max(0, v) / maxY) * ih;
  const line = b.hourly.map((h, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(h.yhat).toFixed(1)}`).join(" ");
  const band = b.hourly.map((h, i) => `${x(i).toFixed(1)},${y(h.hi).toFixed(1)}`).join(" ") + " " +
               b.hourly.map((h, i) => `${x(i).toFixed(1)},${y(h.lo).toFixed(1)}`).reverse().join(" ");
  const grid = [0, 20, 40, 60, 80].filter((v) => v <= maxY).map((v) =>
    `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="#1E2732"/>
     <text x="${m.l - 6}" y="${y(v) + 3.5}" fill="#94A1B1" font-size="9" text-anchor="end">${v}</text>`).join("");
  const thr = [[15, "#35B67A"], [25, "#E8842F"], [50, "#E24B45"]].filter(([v]) => v <= maxY).map(([v, c]) =>
    `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="${c}" stroke-dasharray="3 4"/>
     <text x="${W - m.r + 6}" y="${y(v) + 3.5}" fill="${c}" font-size="9">${v}</text>`).join("");
  const xl = b.hourly.map((h, i) => (i % 6 === 0
    ? `<text x="${x(i)}" y="${H - 6}" fill="#94A1B1" font-size="9" text-anchor="middle">${h.t.slice(11, 13)}:00</text>` : "")).join("");
  $("chart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto">
    ${grid}${thr}
    <polygon points="${band}" fill="rgba(233,238,245,.10)"/>
    <path d="${line}" fill="none" stroke="#E9EEF5" stroke-width="2.2" stroke-linejoin="round"/>
    ${xl}
  </svg>`;
}

function drawHours(b) {
  const pick = b.hourly.filter((_, i) => i % 4 === 0).slice(0, 6);
  $("hours").innerHTML = pick.map((h) =>
    `<li><span class="t">${h.t.slice(11, 16)}</span><span class="v" dir="ltr">${fmt(h.yhat)}</span></li>`).join("");
}

function drawAudiences(b) {
  $("audList").innerHTML = b.audiences.filter((a) => b.messages[a.key]).map((a) => {
    const m = b.messages[a.key];
    return `<div class="aud" data-a="${a.key}" aria-expanded="false">
      <button class="aud-head" style="background:none;border:0;color:inherit;font-family:inherit;width:100%;text-align:right;padding:0">
        <span class="aud-name">${a.label}</span>
        <span class="aud-tag" style="color:${TIER_HEX[b.tier]}">${b.tier_ar}</span>
      </button>
      <p class="aud-text">${m.text}</p>
      <button class="aud-copy">انسخ</button>
    </div>`;
  }).join("");
  const cards = $("audList").querySelectorAll(".aud");
  if (cards.length) cards[0].setAttribute("aria-expanded", "true");
  $("audList").querySelectorAll(".aud").forEach((card) => {
    card.querySelector(".aud-head").addEventListener("click", () => {
      const open = card.getAttribute("aria-expanded") === "true";
      card.setAttribute("aria-expanded", String(!open));
    });
    card.querySelector(".aud-copy").addEventListener("click", async (e) => {
      const key = card.dataset.a;
      try {
        await navigator.clipboard.writeText(brief.messages[key].text);
        e.target.textContent = "تم النسخ";
        setTimeout(() => { e.target.textContent = "انسخ"; }, 1400);
      } catch { e.target.textContent = "النسخ ممنوع"; }
    });
  });
}

function drawDrivers(b) {
  const max = Math.max(...b.drivers.map((d) => Math.abs(d.delta)), 0.1);
  $("drivers").innerHTML = b.drivers.map((d) => {
    const w = Math.max(4, (Math.abs(d.delta) / max) * 100);
    const dir = d.delta < 0 ? "down" : "up";
    const sign = d.delta < 0 ? "−" : "+";
    return `<div class="driver">
      <span class="n">${d.label}</span>
      <span class="track"><span class="fill ${dir}" style="display:block;width:${w}%"></span></span>
      <span class="v ${dir}" dir="ltr">${sign}${fmt(Math.abs(d.delta), 1)}</span>
    </div>`;
  }).join("");
}

(async () => {
  try {
    brief = await getBrief();
    render(brief);
  } catch (err) {
    $("todayMsg").textContent = "مش قادر أجيب التوقع: " + err.message;
  }
  const hash = location.hash.replace("#", "");
  if (["today", "forecast", "audiences", "why"].includes(hash)) setTab(hash);

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/app/sw.js", { scope: "/app/" }).catch(() => {});
  }
})();
