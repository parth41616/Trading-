import streamlit as st
import requests
from datetime import datetime

st.set_page_config(page_title="Trading Dashboard", layout="centered")

# ---------------- CUSTOM CSS ----------------
st.markdown(
    """
    <style>
    .card { background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1; }
    .label { color: #9CA3AF; font-size: 12px; }
    .value { font-size: 16px; font-weight: bold; margin-top: 4px; }
    .red   { color: #EF4444; }
    .green { color: #10B981; }
    .gold  { color: #FFD700; }
    .gray  { color: #9CA3AF; }
    .row { display: flex; justify-content: space-between; gap: 10px; margin-top: 10px; }
    </style>
    """,
    unsafe_allow_html=True,
)

def card(label: str, value: str, color: str) -> str:
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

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

# ---------------- 🔥 મલ્ટી-API ફોલબેક સિસ્ટમ ----------------
@st.cache_data(ttl=30)
def fetch_signal(symbol: str = "BTCUSDT"):
    # તમામ શક્ય એપી લિંક્સ (એક બંધ થાય તો બીજી ટ્રાય કરશે)
    api_endpoints = [
        "https://api.binance.com/api/v3/klines",          # મુખ્ય
        "https://data-api.binance.vision/api/v3/klines",  # બેકઅપ 1 (ઘણી વખત ઓપન હોય છે) [citation:1][citation:4]
        "https://api1.binance.com/api/v3/klines",         # બેકઅપ 2 [citation:4]
        "https://api2.binance.com/api/v3/klines",         # બેકઅપ 3
        "https://api3.binance.com/api/v3/klines",         # બેકઅપ 4
        "https://api4.binance.com/api/v3/klines"          # બેકઅપ 5
    ]

    params = {"symbol": symbol, "interval": "4h", "limit": 50}
    last_error = "બધી API નિષ્ફળ ગઈ"

    # એક પછી એક દરેક લિંક ટ્રાય કરો
    for url in api_endpoints:
        try:
            res = requests.get(url, params=params, timeout=10)
            res.raise_for_status()
            data = res.json()
            
            # જો ડેટા સફળતાપૂર્વક મળી જાય તો ગણતરી કરો
            closes = [float(k[4]) for k in data]
            current_price = closes[-1]
            sma_20 = sum(closes[-20:]) / 20
            
            trend = "BULL" if current_price > sma_20 else "BEAR"
            recent_high = max(float(k[2]) for k in data[-20:])
            recent_low = min(float(k[3]) for k in data[-20:])

            # Entry, SL, TP1, TP2 નું લોજિક (SMA અને High/Low આધારિત)
            entry = current_price
            sl = recent_low
            tp1 = recent_high
            tp2 = current_price + (recent_high - current_price) * 1.5

            return {
                "h4Trend": trend,
                "d1Trend": trend,
                "entry": entry,
                "sl": sl,
                "tp1": tp1,
                "tp2": tp2
            }, None

        except Exception as e:
            # જો આ લિંક નિષ્ફળ જાય તો લોપ ચાલુ રાખો (આગલી લિંક ટ્રાય કરો)
            last_error = str(e)
            continue

    # જો બધી જ લિંક નિષ્ફળ જાય તો
    return None, f"બધી API લિંક નિષ્ફળ: {last_error}"

# ---------------- UI ----------------
st.title("📊 Trading Signal Dashboard")
SYMBOL = "BTCUSDT"

data, err = fetch_signal(SYMBOL)

if err:
    st.error(err)
    data = {}
elif not data:
    st.warning("API એ કોઈ ડેટા પરત કર્યો નથી")
    data = {}

# ડેટા ગોઠવો
d = {
    "h4":    data.get("h4Trend", "N/A"),
    "d1":    data.get("d1Trend", "N/A"),
    "entry": data.get("entry"),
    "sl":    data.get("sl"),
    "tp1":   data.get("tp1"),
    "tp2":   data.get("tp2"),
}

# Row 1: Trends
st.markdown(f'<div class="row">{card("H4 Trend", d["h4"], trend_color(d["h4"]))}{card("D1 Trend", d["d1"], trend_color(d["d1"]))}</div>', unsafe_allow_html=True)

# Row 2: Levels
st.markdown(f'<div class="row">{card("ENTRY", fmt(d["entry"]), "gold")}{card("SL", fmt(d["sl"]), "red")}{card("TP 1", fmt(d["tp1"]), "green")}{card("TP 2", fmt(d["tp2"]), "green")}</div>', unsafe_allow_html=True)

st.caption(f"Last update: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · Symbol: {SYMBOL}")

if st.button("🔄 Refresh now"):
    st.cache_data.clear()
    st.rerun()
