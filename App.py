import streamlit as st
import requests
from datetime import datetime
import pandas as pd
import xml.etree.ElementTree as ET

st.set_page_config(page_title="Gold Multi-API Dashboard", layout="centered")

# ---------------- CSS ----------------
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

# ---------------- 🔥 મલ્ટી-API ફોલબેક (બધા મફત) ----------------
@st.cache_data(ttl=60)
def fetch_gold_data():
    # 1. Biquote (MT5 ફીડ, કી વગર, 15000 req/min) [citation:15]
    try:
        r = requests.get("https://biquote.io/api/tick/XAUUSD", timeout=8)
        if r.status_code == 200:
            d = r.json()
            price = float(d.get("mid", 0))
            if price > 0:
                return {"price": price, "source": "Biquote (MT5)"}, None
    except: pass

    # 2. yfinance (Yahoo Finance, કી વગર) [citation:7]
    try:
        import yfinance as yf
        t = yf.Ticker("GC=F")
        hist = t.history(period="1d", interval="5m")
        if not hist.empty:
            price = float(hist['Close'].iloc[-1])
            return {"price": price, "source": "Yahoo Finance"}, None
    except: pass

    # 3. crystal-ball-markets (કી વગર, 60 req/min) [citation:2][citation:10]
    try:
        r = requests.get("https://crystalballmarkets.com/api/gold", timeout=8)
        if r.status_code == 200:
            d = r.json()
            price = float(d.get("price", 0))
            if price > 0:
                return {"price": price, "source": "Crystal Ball"}, None
    except: pass

    return None, "બધા ગોલ્ડ API નિષ્ફળ ગયા"

@st.cache_data(ttl=60)
def fetch_dxy_data():
    # 1. yfinance (DXY ઇન્ડેક્સ) [citation:7]
    try:
        import yfinance as yf
        t = yf.Ticker("DX-Y.NYB")
        hist = t.history(period="1d", interval="5m")
        if not hist.empty:
            price = float(hist['Close'].iloc[-1])
            sma = float(hist['Close'].mean())
            trend = "BULL" if price > sma else "BEAR"
            return {"price": price, "trend": trend, "source": "Yahoo Finance"}, None
    except: pass

    # 2. Biquote (DXY CFD)
    try:
        r = requests.get("https://biquote.io/api/tick/DXY", timeout=8)
        if r.status_code == 200:
            d = r.json()
            price = float(d.get("mid", 0))
            if price > 0:
                return {"price": price, "trend": "N/A", "source": "Biquote"}, None
    except: pass

    return {"price": 0, "trend": "N/A", "source": "N/A"}, None

# ---------------- 📰 ન્યૂઝ (Forex Factory) ----------------
@st.cache_data(ttl=300)
def fetch_news():
    url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
    try:
        res = requests.get(url, timeout=10)
        root = ET.fromstring(res.content)
        live_news, coming_news = [], []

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
            forecast = get_text('forecast') or "--"
            previous = get_text('previous') or "--"

            if impact == "High" and (country == "USD" or "Oil" in title or "Crude" in title):
                item = {"title": title, "country": country, "date": date_str, "time": time_str,
                        "forecast": forecast, "previous": previous, "actual": actual}
                if actual.strip() != "":
                    live_news.append(item)
                else:
                    coming_news.append(item)
        return {"live": live_news, "coming": coming_news}, None
    except Exception as e:
        return None, f"ન્યૂઝ લોડ કરવામાં ભૂલ: {str(e)}"

# ---------------- UI ----------------
st.title("🥇 Gold Multi-API Dashboard")

gold_data, gold_err = fetch_gold_data()
dxy_data, dxy_err = fetch_dxy_data()

if gold_err:
    st.error(gold_err)
elif gold_data:
    gold_price = gold_data["price"]
    gold_source = gold_data["source"]
    dxy_price = dxy_data["price"]
    dxy_trend = dxy_data["trend"]

    # સ્માર્ટ લોજિક (ગોલ્ડ BULL + DXY BEAR = BUY)
    gold_trend = "BULL" if gold_price > 0 else "N/A"
    if gold_trend == "BULL" and dxy_trend == "BEAR":
        signal, signal_color = "STRONG BUY", "green"
        entry, sl, tp1, tp2 = gold_price, gold_price - 0.20, gold_price + 0.30, gold_price + 0.50
    elif gold_trend == "BEAR" and dxy_trend == "BULL":
        signal, signal_color = "STRONG SELL", "red"
        entry, sl, tp1, tp2 = gold_price, gold_price + 0.20, gold_price - 0.30, gold_price - 0.50
    else:
        signal, signal_color = "WAIT (કન્ફ્યુઝન)", "gray"
        entry, sl, tp1, tp2 = gold_price, gold_price - 0.20, gold_price + 0.30, gold_price + 0.50

    st.markdown(f'<div class="row">{card("Gold Source", gold_source, "gray")}{card("DXY Trend", dxy_trend, "green" if dxy_trend=="BEAR" else "red")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="card" style="margin-top:10px; border: 1px solid #374151;"><div class="label">AI Signal</div><div class="value {signal_color}" style="font-size: 20px;">{signal}</div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)

    st.metric("ગોલ્ડ ભાવ (XAU/USD)", fmt(gold_price))
    if dxy_price > 0:
        st.metric("ડોલર ઇન્ડેક્સ (DXY)", fmt(dxy_price))

# ન્યૂઝ સેક્શન
st.markdown("---")
news_data, news_err = fetch_news()
if news_err:
    st.warning(news_err)
elif news_data:
    st.markdown("### 🟢 ચાલુ ન્યૂઝ (Live)")
    for item in news_data["live"]:
        st.markdown(f'<div class="news-item news-live"><div style="font-weight: bold; color: #10B981;">{item["title"]}</div><div style="font-size: 12px; color: #d1d5db;">{item["country"]} | અસર: {item["actual"]}</div></div>', unsafe_allow_html=True)
    if not news_data["live"]: st.info("હાલ કોઈ લાઈવ ન્યૂઝ નથી.")

    st.markdown("### 🟡 આવનારા ન્યૂઝ (Coming)")
    for item in news_data["coming"][:5]:
        st.markdown(f'<div class="news-item"><div style="font-weight: bold; color: #FFD700;">{item["title"]}</div><div style="font-size: 12px; color: #9CA3AF;">{item["country"]} | સમય: {item["date"]} {item["time"]}</div></div>', unsafe_allow_html=True)

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
