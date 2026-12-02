<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Trading Signal Dashboard</title>
<style>
  body {
    background: #0b1220;
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    padding: 16px;
    color: #fff;
  }
  .row {
    display: flex;
    justify-content: space-between;
    gap: 10px;
    margin-top: 10px;
  }
  .card {
    background-color: #111827;
    padding: 10px;
    border-radius: 8px;
    text-align: center;
    flex: 1;
    min-width: 0;
  }
  .label {
    color: #9CA3AF;
    font-size: 12px;
    letter-spacing: .3px;
  }
  .value {
    font-size: 16px;
    font-weight: bold;
    margin-top: 4px;
    word-break: break-all;
  }
  .value.small { font-size: 14px; }
  .red    { color: #EF4444; }
  .green  { color: #10B981; }
  .gold   { color: #FFD700; }
  .gray   { color: #9CA3AF; }
  .loading { opacity: .55; }
  .banner {
    margin-top: 14px;
    padding: 10px 12px;
    border-radius: 8px;
    font-size: 13px;
    display: none;
  }
  .banner.error {
    display: block;
    background: #3b0d0d;
    border: 1px solid #7f1d1d;
    color: #fca5a5;
  }
  .banner.ok {
    display: block;
    background: #06281b;
    border: 1px solid #065f46;
    color: #6ee7b7;
  }
  button.refresh {
    margin-top: 12px;
    width: 100%;
    padding: 10px;
    border-radius: 8px;
    border: none;
    background: #1f2937;
    color: #e5e7eb;
    font-weight: 600;
    cursor: pointer;
  }
  button.refresh:hover { background: #374151; }
  button.refresh:disabled { opacity: .5; cursor: not-allowed; }
</style>
</head>
<body>

<div class="row">
  <div class="card">
    <div class="label">H4 Trend</div>
    <div id="h4Trend" class="value small gray">--</div>
  </div>
  <div class="card">
    <div class="label">D1 Trend</div>
    <div id="d1Trend" class="value small gray">--</div>
  </div>
</div>

<div class="row">
  <div class="card">
    <div class="label">ENTRY</div>
    <div id="entry" class="value gold">--</div>
  </div>
  <div class="card">
    <div class="label">SL</div>
    <div id="sl" class="value red">--</div>
  </div>
  <div class="card">
    <div class="label">TP 1</div>
    <div id="tp1" class="value green">--</div>
  </div>
  <div class="card">
    <div class="label">TP 2</div>
    <div id="tp2" class="value green">--</div>
  </div>
</div>

<div id="banner" class="banner"></div>

<button id="refreshBtn" class="refresh" onclick="loadDashboard()">🔄 Refresh</button>

<script>
/* ============================================================
   CONFIG — change this to your real endpoint
   ============================================================ */
const CONFIG = {
  // Put your backend URL here. NEVER call exchange APIs directly
  // from the browser (CORS + API-key leak). Use your own proxy.
  API_URL: "/api/signal",     // <-- change to your real URL
  SYMBOL: "BTCUSDT",
  TIMEOUT_MS: 8000,           // abort request after 8s
};

/* ============================================================
   SAFE HELPERS
   ============================================================ */
const $ = (id) => document.getElementById(id);

function setText(id, text, cls) {
  const el = $(id);
  if (!el) return;
  el.textContent = text ?? "--";
  el.className = "value " + (cls || "");
}

function setLoading(isLoading) {
  ["h4Trend", "d1Trend", "entry", "sl", "tp1", "tp2"].forEach((id) => {
    const el = $(id);
    if (el) el.classList.toggle("loading", isLoading);
  });
  const btn = $("refreshBtn");
  if (btn) btn.disabled = isLoading;
}

function showBanner(msg, type) {
  const b = $("banner");
  if (!b) return;
  b.textContent = msg;
  b.className = "banner " + (type || "");
  if (type === "error") {
    // auto-hide error after 6s
    clearTimeout(showBanner._t);
    showBanner._t = setTimeout(() => { b.className = "banner"; }, 6000);
  }
}

/* ============================================================
   FETCH WITH TIMEOUT + RETRY
   ============================================================ */
async function fetchWithTimeout(url, opts = {}, timeout = CONFIG.TIMEOUT_MS) {
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), timeout);
  try {
    const res = await fetch(url, { ...opts, signal: controller.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } finally {
    clearTimeout(id);
  }
}

async function fetchWithRetry(url, opts, retries = 2) {
  let lastErr;
  for (let i = 0; i <= retries; i++) {
    try {
      return await fetchWithTimeout(url, opts);
    } catch (e) {
      lastErr = e;
      if (i < retries) await new Promise(r => setTimeout(r, 500 * (i + 1)));
    }
  }
  throw lastErr;
}

/* ============================================================
   NORMALIZER — accepts many shapes of API response
   ============================================================ */
function normalize(data) {
  if (!data || typeof data !== "object") return null;

  const pick = (...keys) => {
    for (const k of keys) {
      if (data[k] !== undefined && data[k] !== null && data[k] !== "") return data[k];
    }
    return null;
  };

  const num = (v) => {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  };

  return {
    h4Trend: pick("h4Trend", "h4_trend", "h4", "trendH4") ?? null,
    d1Trend: pick("d1Trend", "d1_trend", "d1", "trendD1") ?? null,
    entry:   num(pick("entry", "entryPrice", "entry_price", "price")),
    sl:      num(pick("sl", "stopLoss", "stop_loss")),
    tp1:     num(pick("tp1", "tp_1", "takeProfit1", "tp_1_price")),
    tp2:     num(pick("tp2", "tp_2", "takeProfit2", "tp_2_price")),
  };
}

/* ============================================================
   TREND COLOR
   ============================================================ */
function trendClass(t) {
  if (!t) return "gray";
  const s = String(t).toUpperCase();
  if (s.includes("BULL") || s === "UP" || s === "LONG") return "green";
  if (s.includes("BEAR") || s === "DOWN" || s === "SHORT") return "red";
  return "gray";
}

function fmtPrice(v) {
  if (v === null || v === undefined) return "--";
  // adapt decimals to magnitude
  const n = Number(v);
  if (!Number.isFinite(n)) return "--";
  if (n >= 1000) return n.toFixed(2);
  if (n >= 1) return n.toFixed(4);
  return n.toFixed(6);
}

/* ============================================================
   MAIN LOADER
   ============================================================ */
async function loadDashboard() {
  setLoading(true);
  showBanner("Fetching latest signal…", "ok");

  try {
    const url = `${CONFIG.API_URL}?symbol=${encodeURIComponent(CONFIG.SYMBOL)}&_=${Date.now()}`;
    const raw = await fetchWithRetry(url, {
      headers: { "Accept": "application/json" },
      cache: "no-store",
    });

    const d = normalize(raw);
    if (!d) throw new Error("Invalid API response");

    // If every field is empty, treat as failure
    const hasAny = d.h4Trend || d.d1Trend || d.entry || d.sl || d.tp1 || d.tp2;
    if (!hasAny) throw new Error("API returned empty signal");

    setText("h4Trend", d.h4Trend ?? "N/A", trendClass(d.h4Trend));
    setText("d1Trend", d.d1Trend ?? "N/A", trendClass(d.d1Trend));
    setText("entry", fmtPrice(d.entry), "gold");
    setText("sl",    fmtPrice(d.sl),    "red");
    setText("tp1",   fmtPrice(d.tp1),   "green");
    setText("tp2",   fmtPrice(d.tp2),   "green");

    showBanner(`✅ Signal updated · ${new Date().toLocaleTimeString()}`, "ok");

  } catch (err) {
    console.error("[Dashboard] API error:", err);

    // Graceful fallback UI
    setText("h4Trend", "N/A", "red");
    setText("d1Trend", "N/A", "red");
    setText("entry", "--", "gold");
    setText("sl",    "--", "red");
    setText("tp1",   "--", "green");
    setText("tp2",   "--", "green");

    const msg =
      err.name === "AbortError"
        ? "⏱ Request timed out. Check backend/network."
        : `⚠ API error: ${err.message}. Showing last known state.`;
    showBanner(msg, "error");

  } finally {
    setLoading(false);
  }
}

/* ============================================================
   INIT
   ============================================================ */
document.addEventListener("DOMContentLoaded", () => {
  loadDashboard();
  // auto refresh every 60s (safe)
  setInterval(loadDashboard, 60_000);
});
</script>
</body>
</html>
