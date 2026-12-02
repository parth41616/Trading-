import streamlit as st
import requests
from datetime import datetime

# ---------------- CONFIG ----------------
API_URL = "https://your-backend.com/api/signal"  # <-- change to your real endpoint
SYMBOL  = "BTCUSDT"
TIMEOUT = 8  # seconds

st.set_page_config(page_title="Trading Dashboard", layout="centered")

# ---------------- CUSTOM CSS (safe — inside a string!) ----------------
st.markdown(
    """
    <style>
    .card {
        background-color: #111827;
        padding: 10px;
        border-radius: 8px;
        text-align: center;
        flex: 1;
    }
    .label {
        color: #9CA3AF;
        font-size: 12px;
    }
    .value {
        font-size: 16px;
        font-weight: bold;
        margin-top: 4px;
    }
    .red   { color: #EF4444; }
    .green { color: #10B981; }
    .gold  { color: #FFD700; }
    .gray  { color: #9CA3AF; }
    .row {
        display: flex;
        justify-content: space-between;
        gap: 10px;
        margin-top: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------- HELPERS ----------------
def card(label: str, value: str, color: str) -> str:
    return f"""
    <div class="card">
        <div class="label">{label}</div>
        <div class="value {color}">{value}</div>
    </div>
    """

def fmt(v):
    try:
        n = float(v)
        if n >= 1000: return f"{n:.2f}"
        if n >= 1:    return f"{n:.4f}"
        return f"{n:.6f}"
    except (TypeError, ValueError):
        return "--"

def trend_color(t):
    if not t: return "gray"
    s = str(t).upper()
    if "BULL" in s or s in ("UP", "LONG"):  return "green"
    if "BEAR" in s or s in ("DOWN", "SHORT"): return "red"
    return "gray"

# ---------------- FETCH ----------------
@st.cache_data(ttl=30)  # cache 30s to avoid rate-limit
def fetch_signal(symbol: str):
    try:
        r = requests.get(
            API_URL,
            params={"symbol": symbol, "_": datetime.now().timestamp()},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        return r.json(), None
    except requests.exceptions.Timeout:
        return None, "⏱ Request timed out"
    except requests.exceptions.HTTPError as e:
        return None, f"⚠ HTTP {e.response.status_code}"
    except Exception as e:
        return None, f"⚠ {type(e).__name__}: {e}"

# ---------------- UI ----------------
st.title("📊 Trading Signal Dashboard")

data, err = fetch_signal(SYMBOL)

if err:
    st.error(err)
    # graceful fallback
    data = {}
elif not data:
    st.warning("API returned empty data")
    data = {}

# Normalize keys (accept many shapes)
d = {
    "h4":    data.get("h4Trend")    or data.get("h4_trend")    or data.get("h4"),
    "d1":    data.get("d1Trend")    or data.get("d1_trend")    or data.get("d1"),
    "entry": data.get("entry")      or data.get("entryPrice")  or data.get("entry_price"),
    "sl":    data.get("sl")         or data.get("stopLoss")    or data.get("stop_loss"),
    "tp1":   data.get("tp1")        or data.get("tp_1")        or data.get("takeProfit1"),
    "tp2":   data.get("tp2")        or data.get("tp_2")        or data.get("takeProfit2"),
}

# Row 1: Trends
st.markdown(
    f"""
    <div class="row">
        {card("H4 Trend", d["h4"] or "N/A", trend_color(d["h4"]))}
        {card("D1 Trend", d["d1"] or "N/A", trend_color(d["d1"]))}
    </div>
    """,
    unsafe_allow_html=True,
)

# Row 2: Levels
st.markdown(
    f"""
    <div class="row">
        {card("ENTRY", fmt(d["entry"]), "gold")}
        {card("SL",    fmt(d["sl"]),    "red")}
        {card("TP 1",  fmt(d["tp1"]),   "green")}
        {card("TP 2",  fmt(d["tp2"]),   "green")}
    </div>
    """,
    unsafe_allow_html=True,
)

st.caption(f"Last update: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · Symbol: {SYMBOL}")

if st.button("🔄 Refresh now"):
    st.cache_data.clear()
    st.rerun()
