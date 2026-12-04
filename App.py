import streamlit as st
import requests
import pandas as pd

st.set_page_config(page_title="Gold Dashboard", layout="centered")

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

# 🔴 અહીં નવી કી પેસ્ટ કરો
API_KEY = "4c470e5fed854bbaa4b4c3a38a11499e"

@st.cache_data(ttl=120) # 2 મિનિટ કેશ (લિમિટ બચાવવા)
def fetch_gold_data():
    url = f"https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=5min&outputsize=30&apikey={API_KEY}"
    try:
        res = requests.get(url, timeout=10).json()
        if "values" not in res:
            return None, f"API Error: {res.get('message', 'Limit Exceeded')}"
        
        values = res["values"][::-1]
        current_price = float(values[-1]["close"])
        sma_20 = sum([float(x["close"]) for x in values[-20:]]) / 20
        trend = "BULL" if current_price > sma_20 else "BEAR"
        chart_df = pd.DataFrame({"Price": [float(x["close"]) for x in values]})
        
        return {"price": current_price, "trend": trend, "chart_df": chart_df}, None
    except Exception as e:
        return None, str(e)

st.title("🥇 Gold Dashboard")

gold_data, err = fetch_gold_data()

if err:
    st.error(err)
elif gold_data:
    price = gold_data["price"]
    trend = gold_data["trend"]
    
    if trend == "BULL":
        entry = price
        sl = entry * 0.997
        tp1 = entry * 1.003
        tp2 = entry * 1.005
        color = "green"
    else:
        entry = price
        sl = entry * 1.003
        tp1 = entry * 0.997
        tp2 = entry * 0.995
        color = "red"

    st.markdown(f'<div class="row">{card("Trend", trend, color)}{card("Source", "TwelveData", "gray")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    st.metric("વર્તમાન ભાવ (XAU/USD)", fmt(price))
    st.line_chart(gold_data["chart_df"], height=300, color="#FFD700")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
