import streamlit as st
import requests
from datetime import datetime
import pandas as pd
import xml.etree.ElementTree as ET

st.set_page_config(page_title="Gold & DXY Dashboard", layout="centered")

# ---------------- CSS ----------------
st.markdown("""
<style>
.card { background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1; }
.label { color: #9CA3AF; font-size: 12px; }
.value { font-size: 16px; font-weight: bold; margin-top: 4px; }
.red { color: #EF4444; } .green { color: #10B981; } .gold { color: #FFD700; } .gray { color: #9CA3AF; }
.row { display: flex; justify-content: space-between; gap: 10px; margin-top: 10px; }
.news-item { background: #1f2937; padding: 10px; border-radius: 6px; margin-bottom: 8px; border-left: 4px solid #FFD700; }
.news-high { border-left-color: #EF4444; }
.news-live { border-left-color: #10B981; background: #064e3b; }
</style>
""", unsafe_allow_html=True)

def card(label, value, color):
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

def fmt(v):
    try: return f"{float(v):.2f}"
    except: return "--"

# ---------------- 🔥 TwelveData API (Gold & DXY) ----------------
API_KEY = "fd513a4322ea48e2b9be96cd2ad2e3c6"

@st.cache_data(ttl=60)
def fetch_market_data():
    # 1. સોનાનો ડેટા (XAU/USD)
    url_gold = f"https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=5min&outputsize=30&apikey={API_KEY}"
    # 2. ડોલર ઇન્ડેક્સનો ડેટા (DXY)
    url_dxy = f"https://api.twelvedata.com/time_series?symbol=DXY&interval=5min&outputsize=30&apikey={API_KEY}"
    
    try:
        # સોનાનો ડેટા
        res_gold = requests.get(url_gold, timeout=10).json()
        if "values" not in res_gold:
            return None, "સોનાનો ડેટા મળ્યો નથી (API Limit?)"
        gold_vals = res_gold["values"][::-1]
        gold_price = float(gold_vals[-1]["close"])
        
        # સોનાનો ટ્રેન્ડ (SMA 20)
        sma_gold = sum([float(x["close"]) for x in gold_vals[-20:]]) / 20
        gold_trend = "BULL" if gold_price > sma_gold else "BEAR"
        
        # ડોલરનો ડેટા
        res_dxy = requests.get(url_dxy, timeout=10).json()
        if "values" not in res_dxy:
            return None, "ડોલરનો ડેટા મળ્યો નથી (API Limit?)"
        dxy_vals = res_dxy["values"][::-1]
        dxy_price = float(dxy_vals[-1]["close"])
        
        # ડોલરનો ટ્રેન્ડ (SMA 20)
        sma_dxy = sum([float(x["close"]) for x in dxy_vals[-20:]]) / 20
        dxy_trend = "BULL" if dxy_price > sma_dxy else "BEAR"
        
        # ચાર્ટ માટે ડેટા
        gold_chart = pd.DataFrame({"Price": [float(x["close"]) for x in gold_vals]})
        
        return {
            "gold_price": gold_price, "gold_trend": gold_trend,
            "dxy_price": dxy_price, "dxy_trend": dxy_trend,
            "gold_chart": gold_chart
        }, None
        
    except Exception as e:
        return None, f"ડેટા લાવવામાં ભૂલ: {str(e)}"

# ---------------- 📰 ન્યૂઝ (Coming vs Live) ----------------
@st.cache_data(ttl=300)
def fetch_news():
    url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
    try:
        res = requests.get(url, timeout=10)
        root = ET.fromstring(res.content)
        
        live_news = []
        coming_news = []

        for event in root.findall('event'):
            title = event.find('title').text
            country = event.find('country').text
            impact = event.find('impact').text
            date_str = event.find('date').text
            time_str = event.find('time').text
            actual = event.find('actual').text
            
            if impact == "High" and (country == "USD" or "Oil" in title or "Crude" in title):
                item = {
                    "title": title, "country": country, "date": date_str, "time": time_str,
                    "forecast": event.find('forecast').text or '--',
                    "previous": event.find('previous').text or '--',
                    "actual": actual
                }
                if actual and actual.strip() != "":
                    live_news.append(item)
                else:
                    coming_news.append(item)

        return {"live": live_news, "coming": coming_news}, None
    except Exception as e:
        return None, f"ન્યૂઝ લોડ કરવામાં ભૂલ: {str(e)}"

# ---------------- UI ----------------
st.title("🥇 Gold & DXY Dashboard")

data, err = fetch_market_data()

if err:
    st.error(err)
elif data:
    gold_price = data["gold_price"]
    gold_trend = data["gold_trend"]
    dxy_price = data["dxy_price"]
    dxy_trend = data["dxy_trend"]
    
    # ==========================================
    # 🧠 સ્માર્ટ લોજિક (કોમ્બાઈન્ડ ટ્રેન્ડ)
    # ==========================================
    # જો ડોલર BEAR હોય અને ગોલ્ડ BULL હોય -> મજબૂત BUY
    # જો ડોલર BULL હોય અને ગોલ્ડ BEAR હોય -> મજબૂત SELL
    # અન્યથા -> કન્ફ્યુઝન (રાહ જુઓ)
    
    if gold_trend == "BULL" and dxy_trend == "BEAR":
        signal = "STRONG BUY"
        signal_color = "green"
        entry, sl, tp1, tp2 = gold_price, gold_price - 0.20, gold_price + 0.30, gold_price + 0.50
    elif gold_trend == "BEAR" and dxy_trend == "BULL":
        signal = "STRONG SELL"
        signal_color = "red"
        entry, sl, tp1, tp2 = gold_price, gold_price + 0.20, gold_price - 0.30, gold_price - 0.50
    else:
        signal = "WAIT (કન્ફ્યુઝન)"
        signal_color = "gray"
        entry, sl, tp1, tp2 = gold_price, gold_price - 0.20, gold_price + 0.30, gold_price + 0.50

    # ડેટા ડિસ્પ્લે
    st.markdown(f'<div class="row">{card("Gold Trend", gold_trend, "green" if gold_trend=="BULL" else "red")}{card("DXY Trend", dxy_trend, "green" if dxy_trend=="BULL" else "red")}</div>', unsafe_allow_html=True)
    
    # સ્માર્ટ સિગ્નલ
    st.markdown(f'<div class="card" style="margin-top:10px; border: 1px solid #374151;"><div class="label">AI Combined Signal</div><div class="value {signal_color}" style="font-size: 20px;">{signal}</div></div>', unsafe_allow_html=True)

    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    
    st.metric("વર્તમાન ગોલ્ડ ભાવ (XAU/USD)", fmt(gold_price))
    st.metric("વર્તમાન ડોલર ઇન્ડેક્સ (DXY)", fmt(dxy_price))
    
    st.line_chart(data["gold_chart"], height=250, color="#FFD700")

# ==========================================
# 📰 ન્યૂઝ સેક્શન
# ==========================================
st.markdown("---")
news_data, news_err = fetch_news()

if news_err:
    st.warning(news_err)
elif news_data:
    st.markdown("### 🟢 ચાલુ / પબ્લિશ થયેલા ન્યૂઝ (Live)")
    if news_data["live"]:
        for item in news_data["live"]:
            st.markdown(f'<div class="news-item news-live"><div style="font-weight: bold; color: #10B981;">{item["title"]}</div><div style="font-size: 12px; color: #d1d5db;">{item["country"]} | અસર: <span style="color: #EF4444;">{item["actual"]}</span> (અગાઉ: {item["previous"]})</div></div>', unsafe_allow_html=True)
    else:
        st.info("હાલમાં કોઈ લાઈવ ન્યૂઝ નથી.")

    st.markdown("### 🟡 આવનારા ન્યૂઝ (Coming Soon)")
    if news_data["coming"]:
        for item in news_data["coming"][:5]:
            st.markdown(f'<div class="news-item"><div style="font-weight: bold; color: #FFD700;">{item["title"]}</div><div style="font-size: 12px; color: #9CA3AF;">{item["country"]} | સમય: {item["date"]} {item["time"]}</div><div style="font-size: 11px; color: #6B7280;">અંદાજ: {item["forecast"]} | અગાઉ: {item["previous"]}</div></div>', unsafe_allow_html=True)
    else:
        st.info("આગામી કોઈ ન્યૂઝ નથી.")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
