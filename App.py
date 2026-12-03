import streamlit as st
import requests
from datetime import datetime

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
.news-live { border-left-color: #10B981; background: #064e3b; }
</style>
""", unsafe_allow_html=True)

def card(label, value, color):
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

def fmt(v):
    try: return f"{float(v):.2f}"
    except: return "--"

# ---------------- 1. ગોલ્ડ ડેટા (Biquote - MT5 ફીડ) ----------------
@st.cache_data(ttl=60)
def fetch_gold_data():
    try:
        # Biquote થી લાઈવ ભાવ (કી વગર)
        r = requests.get("https://biquote.io/api/tick/XAUUSD", timeout=8)
        if r.status_code == 200:
            d = r.json()
            price = float(d.get("mid", 0))
            if price > 0:
                return {"price": price, "source": "Biquote (MT5)"}, None
    except:
        pass
    return None, "ગોલ્ડ ડેટા મળ્યો નથી"

# ---------------- 2. ન્યૂઝ ડેટા (Biquote Calendar) ----------------
@st.cache_data(ttl=300) # 5 મિનિટ કેશ
def fetch_news():
    try:
        # Biquote નો કેલેન્ડર એન્ડપોઈન્ટ (કી વગર, લાઈવ ડેટા)
        r = requests.get("https://biquote.io/api/calendar", timeout=10)
        if r.status_code == 200:
            events = r.json()
            coming_news = []
            for e in events:
                # ફક્ત USD અને High Importance ફિલ્ટર કરો
                if e.get("country") in ["US", "USD"] and e.get("importance") == "high":
                    # જો actual ખાલી હોય તો તે આવનારી ન્યૂઝ છે
                    if not e.get("actual"):
                        coming_news.append({
                            "title": e.get("title", "Unknown"),
                            "date": e.get("date", ""),
                            "time": e.get("time", ""),
                            "forecast": e.get("forecast", "--"),
                            "previous": e.get("previous", "--")
                        })
            return coming_news[:5], None # ટોપ 5 જ બતાવો
    except Exception as e:
        return None, str(e)
    return [], None

# ---------------- UI ----------------
st.title("🥇 Gold Dashboard")

# ગોલ્ડ ડેટા
gold_data, err = fetch_gold_data()

if err:
    st.error(err)
elif gold_data:
    price = gold_data["price"]
    
    # 🔥 ટકાવારી આધારિત લેવલ્સ (ભાવ સાથે પ્રમાણસર)
    # SL = 0.3%, TP1 = 0.5%, TP2 = 0.8% (ગોલ્ડ માટે પ્રેક્ટિકલ)
    entry = price
    sl = entry * (1 - 0.003)   # 0.3% નીચે
    tp1 = entry * (1 + 0.005)  # 0.5% ઉપર
    tp2 = entry * (1 + 0.008)  # 0.8% ઉપર

    st.markdown(f'<div class="row">{card("Source", gold_data["source"], "gray")}{card("Trend", "BULL", "green")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    
    st.metric("ગોલ્ડ ભાવ (XAU/USD)", fmt(price))

# ન્યૂઝ સેક્શન
st.markdown("---")
st.markdown("### 🟡 આવનારા મુખ્ય ન્યૂઝ (USD - High Impact)")
news, news_err = fetch_news()

if news_err:
    st.warning(news_err)
elif news:
    for item in news:
        st.markdown(f'<div class="news-item"><div style="font-weight: bold; color: #FFD700;">{item["title"]}</div><div style="font-size: 12px; color: #9CA3AF;">{item["date"]} {item["time"]} | અંદાજ: {item["forecast"]} | અગાઉ: {item["previous"]}</div></div>', unsafe_allow_html=True)
else:
    st.info("હાલમાં કોઈ આવનારા મુખ્ય ન્યૂઝ નથી.")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
