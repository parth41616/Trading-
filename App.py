import streamlit as st
import requests
from datetime import datetime
import pandas as pd
import xml.etree.ElementTree as ET

st.set_page_config(page_title="Gold Dashboard", layout="centered")

# ---------------- CSS ----------------
st.markdown("""
<style>
.card { background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1; }
.label { color: #9CA3AF; font-size: 12px; }
.value { font-size: 16px; font-weight: bold; margin-top: 4px; }
.red { color: #EF4444; } .green { color: #10B981; } .gold { color: #FFD700; } .gray { color: #9CA3AF; }
.row { display: flex; justify-content: space-between; gap: 10px; margin-top: 10px; }
.news-item { background: #1f2937; padding: 10px; border-radius: 6px; margin-bottom: 8px; border-left: 4px solid #FFD700; }
</style>
""", unsafe_allow_html=True)

def card(label, value, color):
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

def fmt(v):
    try: return f"{float(v):.2f}"
    except: return "--"

# ---------------- 1. ગોલ્ડ ડેટા (TwelveData) ----------------
API_KEY = "fd513a4322ea48e2b9be96cd2ad2e3c6"

@st.cache_data(ttl=60)
def fetch_gold_data():
    url = f"https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=5min&outputsize=30&apikey={API_KEY}"
    try:
        res = requests.get(url, timeout=10).json()
        if "values" not in res:
            return None, f"API Error: {res.get('message', 'Limit Exceeded')}"
        
        values = res["values"][::-1]
        current_price = float(values[-1]["close"])
        
        # ટ્રેન્ડ ગણતરી (SMA 20)
        sma_20 = sum([float(x["close"]) for x in values[-20:]]) / 20
        trend = "BULL" if current_price > sma_20 else "BEAR"
        
        return {"price": current_price, "trend": trend}, None
    except Exception as e:
        return None, str(e)

# ---------------- 2. ન્યૂઝ ડેટા (Forex Factory) ----------------
@st.cache_data(ttl=300)
def fetch_news():
    url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
    try:
        res = requests.get(url, timeout=10)
        root = ET.fromstring(res.content)
        coming_news = []

        for event in root.findall('event'):
            def get_text(tag):
                el = event.find(tag)
                return el.text if el is not None and el.text is not None else ""

            title = get_text('title')
            country = get_text('country')
            impact = get_text('impact')
            date_str = get_text('date')
            time_str = get_text('time')
            actual = get_text('actual')

            # ફક્ત USD અને High Impact જ બતાવો
            if impact == "High" and country == "USD":
                if not actual.strip(): # જો રિઝલ્ટ આવ્યું નથી (આવનારી ન્યૂઝ)
                    coming_news.append({
                        "title": title, "date": date_str, "time": time_str
                    })
        
        return coming_news[:5], None
    except Exception as e:
        return None, str(e)

# ---------------- UI ----------------
st.title("🥇 Gold Dashboard")

gold_data, err = fetch_gold_data()

if err:
    st.error(err)
elif gold_data:
    price = gold_data["price"]
    trend = gold_data["trend"]
    
    # 🔥 લેવલ્સ (ટકાવારી આધારિત - પ્રેક્ટિકલ)
    if trend == "BULL":
        entry = price
        sl = entry * 0.997    # 0.3% નીચે
        tp1 = entry * 1.003   # 0.3% ઉપર
        tp2 = entry * 1.005   # 0.5% ઉપર
        color = "green"
    else:
        entry = price
        sl = entry * 1.003    # 0.3% ઉપર
        tp1 = entry * 0.997   # 0.3% નીચે
        tp2 = entry * 0.995   # 0.5% નીચે
        color = "red"

    st.markdown(f'<div class="row">{card("Trend", trend, color)}{card("Source", "TwelveData", "gray")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    
    st.metric("વર્તમાન ભાવ (XAU/USD)", fmt(price))

# ==========================================
# ન્યૂઝ સેક્શન (નીચે)
# ==========================================
st.markdown("---")
st.markdown("### 🟡 આવનારા મુખ્ય ન્યૂઝ (USD - High Impact)")
news, news_err = fetch_news()

if news_err:
    st.warning(news_err)
elif news:
    for item in news:
        st.markdown(f'<div class="news-item"><div style="font-weight: bold; color: #FFD700;">{item["title"]}</div><div style="font-size: 12px; color: #9CA3AF;">તારીખ: {item["date"]} | સમય: {item["time"]}</div></div>', unsafe_allow_html=True)
else:
    st.info("હાલમાં કોઈ આવનારા મુખ્ય ન્યૂઝ નથી.")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
