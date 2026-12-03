import streamlit as st
import requests
from datetime import datetime

st.set_page_config(page_title="Gold Trading Dashboard", layout="centered")

# ---------------- CSS ----------------
st.markdown("""
<style>
.card { background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1; }
.label { color: #9CA3AF; font-size: 12px; }
.value { font-size: 16px; font-weight: bold; margin-top: 4px; }
.red { color: #EF4444; } .green { color: #10B981; } .gold { color: #FFD700; } .gray { color: #9CA3AF; }
.row { display: flex; justify-content: space-between; gap: 10px; margin-top: 10px; }
</style>
""", unsafe_allow_html=True)

def card(label, value, color):
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

def fmt(v):
    try: return f"{float(v):.2f}"
    except: return "--"

# ---------------- બહુવિધ API ફોલબેક ----------------
@st.cache_data(ttl=60)
def fetch_gold_data():
    # તમારી TwelveData કી
    TD_KEY = "fd513a4322ea48e2b9be96cd2ad2e3c6"
    
    # 1. XAUS.com (કી વગર, સૌથી વિશ્વસનીય)
    try:
        r = requests.get("https://xaus.com/api/v1/spot?compact=1", timeout=8)
        d = r.json()
        if d.get("spot_usd_oz"):
            return {"price": float(d["spot_usd_oz"]), "source": "XAUS.com"}, None
    except: pass

    # 2. TwelveData (5 મિનિટ K-લાઇન, ટ્રેન્ડ ગણતરી માટે)
    try:
        url = f"https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=5min&outputsize=30&apikey={TD_KEY}"
        r = requests.get(url, timeout=8)
        d = r.json()
        if "values" in d:
            vals = d["values"][::-1]
            return {
                "price": float(vals[-1]["close"]),
                "high": max(float(x["high"]) for x in vals[-20:]),
                "low": min(float(x["low"]) for x in vals[-20:]),
                "source": "TwelveData"
            }, None
    except: pass

    return None, "બધા API નિષ્ફળ ગયા, પછી ફરી પ્રયાસ કરો"

# ---------------- મુખ્ય લોજિક ----------------
st.title("🥇 Gold (XAU/USD) Dashboard")

data, err = fetch_gold_data()

if err:
    st.error(err)
elif data:
    price = data["price"]
    
    # MT5 ફિક્સ પોઈન્ટ લોજિક (ચોકસાઈ સુનિશ્ચિત કરવા)
    # ટ્રેન્ડ નક્કી કરો (જો ઉચ્ચ નીચ હોય તો ગણતરી કરો, નહીં તો વર્તમાન ભાવ આધારિત)
    if "high" in data and "low" in data:
        is_bull = price > (data["high"] + data["low"]) / 2
    else:
        is_bull = True # ડિફોલ્ટ
    
    if is_bull:
        entry, sl, tp1, tp2 = price, price - 0.20, price + 0.30, price + 0.50
        trend_color = "green"
    else:
        entry, sl, tp1, tp2 = price, price + 0.20, price - 0.30, price - 0.50
        trend_color = "red"

    # ડિસ્પ્લે
    st.markdown(f'<div class="row">{card("Trend", "BULL" if is_bull else "BEAR", trend_color)}{card("Source", data["source"], "gray")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    
    # ડિજિટલ ભાવ પ્રદર્શન
    st.metric("વર્તમાન ભાવ (XAU/USD)", fmt(price))
    
    st.caption(f"અપડેટ સમય: {datetime.now().strftime('%H:%M:%S')} | સ્ત્રોત: {data['source']}")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
