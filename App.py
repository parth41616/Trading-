import streamlit as st
import requests
from datetime import datetime

st.set_page_config(page_title="Gold Trading Dashboard", layout="centered")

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
        return f"{float(v):.2f}"
    except (TypeError, ValueError):
        return "--"

# ---------------- 🔥 Yahoo Finance થી ગોલ્ડ ડેટા લાવો ----------------
@st.cache_data(ttl=60) # 1 મિનિટ માટે કેશ કરો
def fetch_gold_data():
    # GC=F એ ગોલ્ડ ફ્યુચર્સ નું ટિકર છે (XAU/USD થી લગભગ સમાન ચાલે છે)
    url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=1h&range=5d"
    headers = {'User-Agent': 'Mozilla/5.0'}
    
    try:
        res = requests.get(url, headers=headers, timeout=10)
        res.raise_for_status()
        data = res.json()
        
        result = data['chart']['result'][0]
        closes = result['indicators']['quote'][0]['close']
        highs = result['indicators']['quote'][0]['high']
        lows = result['indicators']['quote'][0]['low']
        
        # ખાલી ડેટા ફિલ્ટર કરો
        valid_data = [(c, h, l) for c, h, l in zip(closes, highs, lows) if c is not None and h is not None and l is not None]
        
        current_price = valid_data[-1][0]
        
        # H4 અને D1 ટ્રેન્ડ ગણવા માટે 20 અને 50 ની સરેરાશ
        sma_20 = sum([x[0] for x in valid_data[-20:]]) / 20
        sma_50 = sum([x[0] for x in valid_data[-50:]]) / 50
        
        # ટ્રેન્ડ લોજિક (જો ભાવ સરેરાશ થી ઉપર હોય તો BULL, નીચે હોય તો BEAR)
        h4_trend = "BULL" if sma_20 > sma_50 else "BEAR"
        d1_trend = "BULL" if current_price > sma_50 else "BEAR"
        
        # છેલ્લા 10 કેન્ડલ ના આધારે Support/Resistance શોધો
        recent_high = max([x[1] for x in valid_data[-10:]])
        recent_low = min([x[2] for x in valid_data[-10:]])
        
        return {
            "price": current_price,
            "h4": h4_trend,
            "d1": d1_trend,
            "high": recent_high,
            "low": recent_low
        }, None
        
    except Exception as e:
        return None, f"ડેટા લાવવામાં ભૂલ: {str(e)}"

# ---------------- UI ----------------
st.title("🥇 Gold (XAU/USD) Signal Dashboard")
SYMBOL = "GC=F (Gold Futures)"

data, err = fetch_gold_data()

if err:
    st.error(err)
    data = {}
elif not data:
    st.warning("ડેટા મળ્યો નથી")
    data = {}

if data:
    current_price = data["price"]
    h4_trend = data["h4"]
    d1_trend = data["d1"]
    recent_high = data["high"]
    recent_low = data["low"]

    # ટ્રેડિંગ લોજિક (BUY કે SELL?)
    if h4_trend == "BULL":
        entry = current_price
        sl = recent_low
        tp1 = current_price + (recent_high - recent_low) * 0.5
        tp2 = current_price + (recent_high - recent_low) * 1.0
    else: # BEAR
        entry = current_price
        sl = recent_high
        tp1 = current_price - (recent_high - recent_low) * 0.5
        tp2 = current_price - (recent_high - recent_low) * 1.0

    # રંગો નક્કી કરો
    color_h4 = "green" if h4_trend == "BULL" else "red"
    color_d1 = "green" if d1_trend == "BULL" else "red"

    # Row 1: Trends
    st.markdown(f'<div class="row">{card("H4 Trend", h4_trend, color_h4)}{card("D1 Trend", d1_trend, color_d1)}</div>', unsafe_allow_html=True)

    # Row 2: Levels
    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP 1", fmt(tp1), "green")}{card("TP 2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)

    st.caption(f"Last update: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · Symbol: {SYMBOL}")

if st.button("🔄 Refresh now"):
    st.cache_data.clear()
    st.rerun()
