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
        n = float(v)
        return f"{n:.2f}"  # ગોલ્ડ માટે 2 દશાંશ સ્થાન સામાન્ય છે
    except (TypeError, ValueError):
        return "--"

# ---------------- 🔥 ગોલ્ડ માટે મલ્ટી-API ફોલબેક ----------------
@st.cache_data(ttl=30)
def fetch_gold_signal():
    # એક બંધ થાય તો બીજી ટ્રાય કરવા માટેની લિંક્સ
    # 1. Gold-API (ખૂબ ઝડપી, દર 30 સેકન્ડે અપડેટ થાય છે) [citation:4][citation:9]
    # 2. XAUS (કોઈ કી ની જરૂર નથી, ભરોસાપાત્ર) [citation:7]
    api_endpoints = [
        "https://api.gold-api.com/price/XAU",  
        "https://xaus.com/api/v1/spot"         
    ]

    last_error = "બધી ગોલ્ડ API નિષ્ફળ ગઈ"

    for url in api_endpoints:
        try:
            res = requests.get(url, timeout=10)
            res.raise_for_status()
            data = res.json()

            # ડેટા પ્રોસેસિંગ (અલગ અલગ API ના રિસ્પોન્સ ફોર્મેટ મુજબ)
            if "gold-api.com" in url:
                current_price = float(data["price"])
            else: # xaus.com
                current_price = float(data["spot_usd_oz"])

            # ટ્રેન્ડ અને લેવલ્સ ની ગણતરી (અંદાજિત લોજિક)
            # નોંધ: સાચા ટ્રેન્ડ માટે ઐતિહાસિક ડેટા જોઈએ, અહીં સિમ્પલ લોજિક છે
            trend = "BULL" if current_price > 4000 else "BEAR" # ઉદાહરણ રૂપે
            
            # Entry, SL, TP1, TP2 (પ્રાઇસ રેન્જ આધારિત)
            entry = current_price
            sl = current_price * 0.98   # 2% નીચે સ્ટોપ લોસ
            tp1 = current_price * 1.02  # 2% ઉપર ટાર્ગેટ 1
            tp2 = current_price * 1.04  # 4% ઉપર ટાર્ગેટ 2

            return {
                "h4Trend": trend,
                "d1Trend": trend,
                "entry": entry,
                "sl": sl,
                "tp1": tp1,
                "tp2": tp2,
                "source": url  # કઈ લિંક વપરાઈ તે જાણવા
            }, None

        except Exception as e:
            last_error = str(e)
            continue # આગલી લિંક ટ્રાય કરો

    return None, f"બધી API નિષ્ફળ: {last_error}"

# ---------------- UI ----------------
st.title("🥇 Gold (XAU/USD) Signal Dashboard")
SYMBOL = "XAUUSD"

data, err = fetch_gold_signal()

if err:
    st.error(err)
    data = {}
elif not data:
    st.warning("API એ કોઈ ડેટા પરત કર્યો નથી")
    data = {}

d = {
    "h4":    data.get("h4Trend", "N/A"),
    "d1":    data.get("d1Trend", "N/A"),
    "entry": data.get("entry"),
    "sl":    data.get("sl"),
    "tp1":   data.get("tp1"),
    "tp2":   data.get("tp2"),
}

# Row 1: Trends
st.markdown(f'<div class="row">{card("H4 Trend", d["h4"], "gray")}{card("D1 Trend", d["d1"], "gray")}</div>', unsafe_allow_html=True)

# Row 2: Levels
st.markdown(f'<div class="row">{card("ENTRY", fmt(d["entry"]), "gold")}{card("SL", fmt(d["sl"]), "red")}{card("TP 1", fmt(d["tp1"]), "green")}{card("TP 2", fmt(d["tp2"]), "green")}</div>', unsafe_allow_html=True)

st.caption(f"Last update: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · Symbol: {SYMBOL}")

if st.button("🔄 Refresh now"):
    st.cache_data.clear()
    st.rerun()
