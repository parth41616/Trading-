import streamlit as st
from datetime import datetime
from biquote import Biquote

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

# ---------------- Biquote ક્લાયન્ટ શરૂ કરો ----------------
bq = Biquote()

# ---------------- 1. સોનાનો ડેટા (Biquote) ----------------
@st.cache_data(ttl=60)
def fetch_gold_data():
    try:
        # XAUUSD નો રિયલ-ટાઇમ ક્વોટ મેળવો
        tick = bq.tick("XAUUSD")
        price = tick["mid"]
        
        # 1 કલાકની K-લાઇન મેળવો, ટ્રેન્ડ નક્કી કરવા માટે
        bars = bq.ohlc("XAUUSD", interval="1h", limit=30)
        if not bars:
            return {"price": price, "trend": "N/A"}, None
            
        closes = [b["close"] for b in bars]
        sma_20 = sum(closes[-20:]) / 20
        trend = "BULL" if price > sma_20 else "BEAR"
        
        return {"price": price, "trend": trend}, None
    except Exception as e:
        return None, f"Biquote ડેટા એરર: {e}"

# ---------------- 2. ભવિષ્યના ન્યૂઝ (Biquote કેલેન્ડર) ----------------
@st.cache_data(ttl=300)
def fetch_news():
    try:
        # ફક્ત યુએસડી અને ઊંચી અસરવાળા ઇવેન્ટ્સ મેળવો
        events = bq.calendar(importance="high", countries="US")
        
        coming_news = []
        now = datetime.now()
        
        for e in events:
            # જો actual ખાલી હોય, તેનો અર્થ છે કે તે હજુ પ્રકાશિત થયું નથી (ભવિષ્યનું ઇવેન્ટ)
            if not e.get("actual"):
                # સમય ફિલ્ડરિંગ (જો Biquote સમય સ્ટેમ્પ આપે તો)
                # Biquote નું કેલેન્ડર સામાન્ય રીતે વર્તમાન સપ્તાહના ઇવેન્ટ્સ આપે છે, તેથી સીધું ઉમેરો
                coming_news.append({
                    "title": e.get("title", "Unknown"),
                    "date": e.get("date", ""),
                    "time": e.get("time", "")
                })
        
        # શા માટે ફક્ત ભવિષ્યના દેખાય છે તેની ખાતરી કરવા માટે, અમે ફક્ત પ્રથમ 10 લઈએ છીએ
        return coming_news[:10], None
    except Exception as e:
        return None, f"ન્યૂઝ એરર: {e}"

# ---------------- UI ----------------
st.title("🥇 Gold Dashboard (Biquote MT5 ફીડ)")

gold_data, err = fetch_gold_data()

if err:
    st.error(err)
elif gold_data:
    price = gold_data["price"]
    trend = gold_data["trend"]
    
    # લેવલ લોજિક (ટકાવારી આધારિત)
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

    st.markdown(f'<div class="row">{card("Trend", trend, color)}{card("Source", "Biquote MT5", "gray")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    
    st.metric("વર્તમાન ભાવ (XAU/USD)", fmt(price))

# ન્યૂઝ સેક્શન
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
