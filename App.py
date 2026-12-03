import streamlit as st
import requests
from datetime import datetime
import pandas as pd
import xml.etree.ElementTree as ET
import yfinance as yf

st.set_page_config(page_title="Gold Multi-API Dashboard", layout="centered")

# CSS (અગાઉનું જ)
st.markdown("""
<style>
.card { background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1; }
.label { color: #9CA3AF; font-size: 12px; }
.value { font-size: 16px; font-weight: bold; margin-top: 4px; }
.red { color: #EF4444; } .green { color: #10B981; } .gold { color: #FFD700; } .gray { color: #9CA3AF; }
.row { display: flex; justify-content: space-between; gap: 10px; margin-top: 10px; }
.news-item { background: #1f2937; padding: 10px; border-radius: 6px; margin-bottom: 8px; border-left: 4px solid #FFD700; }
.news-live { border-left-color: #10B981; background: #064e3b; }
</style>
""", unsafe_allow_html=True)

def card(label, value, color):
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

def fmt(v):
    try: return f"{float(v):.2f}"
    except: return "--"

# ---------------- ડેટા ફેચિંગ ----------------
@st.cache_data(ttl=60)
def fetch_gold_data():
    # મુખ્ય API (Biquote અથવા Yahoo)
    try:
        r = requests.get("https://biquote.io/api/tick/XAUUSD", timeout=8)
        if r.status_code == 200 and float(r.json().get("mid", 0)) > 0:
            return {"price": float(r.json().get("mid")), "source": "Biquote"}, None
    except: pass

    try:
        t = yf.Ticker("GC=F")
        hist = t.history(period="1d", interval="5m")
        if not hist.empty:
            return {"price": float(hist['Close'].iloc[-1]), "source": "Yahoo Finance"}, None
    except: pass

    return None, "એપીઆઈ નિષ્ફળ"

# ---------------- ન્યૂઝ (ફક્ત આવનારા 2 દિવસના) ----------------
@st.cache_data(ttl=3600)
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
            date_str = get_text('date') # Format: 12-04-2026
            time_str = get_text('time')
            actual = get_text('actual')

            if impact == "High" and (country == "USD" or "Oil" in title):
                # જો actual ખાલી હોય (એટલે કે ભવિષ્યમાં આવવાનું હોય)
                if not actual.strip():
                    coming_news.append({
                        "title": title, "country": country, 
                        "date": date_str, "time": time_str
                    })
        
        # તારીખ પ્રમાણે સોર્ટ કરો (જૂનાથી નવા)
        coming_news = sorted(coming_news, key=lambda x: datetime.strptime(x["date"], "%m-%d-%Y"))
        
        return coming_news, None
    except Exception as e:
        return None, str(e)

# ---------------- UI ----------------
st.title("🥇 Gold Dashboard")

gold_data, err = fetch_gold_data()

if err:
    st.error(err)
elif gold_data:
    price = gold_data["price"]
    
    # 🔥 લેવલ્સને વધુ પ્રેક્ટિકલ બનાવો (સોના માટે 5 થી 15 પોઈન્ટ)
    # ધારો કે ટ્રેન્ડ BULL છે
    entry = price
    sl = entry - 3.00       # 3 ડોલર નીચે SL
    tp1 = entry + 5.00      # 5 ડોલર ઉપર TP1
    tp2 = entry + 8.00      # 8 ડોલર ઉપર TP2

    st.markdown(f'<div class="row">{card("Source", gold_data["source"], "gray")}{card("Trend", "BULL", "green")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    
    st.metric("ગોલ્ડ ભાવ", fmt(price))

# ન્યૂઝ સેક્શન
st.markdown("---")
st.markdown("### 🟡 આવનારા મુખ્ય ન્યૂઝ")
news, news_err = fetch_news()

if news:
    for item in news[:5]: # ટોપ 5
        st.markdown(f'<div class="news-item"><div style="font-weight: bold; color: #FFD700;">{item["title"]}</div><div style="font-size: 12px; color: #9CA3AF;">{item["country"]} | સમય: {item["date"]} {item["time"]}</div></div>', unsafe_allow_html=True)
else:
    st.info("કોઈ આવનારા ન્યૂઝ મળ્યા નથી.")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
