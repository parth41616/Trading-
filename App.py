import streamlit as st
import requests
from datetime import datetime
import plotly.graph_objects as go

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

# ---------------- 🔥 Yahoo Finance થી ડેટા લાવો ----------------
@st.cache_data(ttl=60)
def fetch_gold_data():
    # 1h interval, 5d range (ચાર્ટ માટે વધુ કેન્ડલ જોઈએ)
    url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=1h&range=5d"
    headers = {'User-Agent': 'Mozilla/5.0'}
    
    try:
        res = requests.get(url, headers=headers, timeout=10)
        res.raise_for_status()
        data = res.json()
        
        result = data['chart']['result'][0]
        timestamps = result['timestamp']
        quotes = result['indicators']['quote'][0]
        closes = quotes['close']
        opens = quotes['open']
        highs = quotes['high']
        lows = quotes['low']
        
        # ખાલી ડેટા ફિલ્ટર કરો
        valid_data = []
        for i in range(len(timestamps)):
            if closes[i] is not None and opens[i] is not None and highs[i] is not None and lows[i] is not None:
                valid_data.append({
                    "time": datetime.fromtimestamp(timestamps[i]),
                    "open": opens[i],
                    "high": highs[i],
                    "low": lows[i],
                    "close": closes[i]
                })
        
        current_price = valid_data[-1]["close"]
        
        # ટ્રેન્ડ લોજિક
        sma_20 = sum([x["close"] for x in valid_data[-20:]]) / 20
        sma_50 = sum([x["close"] for x in valid_data[-50:]]) / 50
        
        h4_trend = "BULL" if sma_20 > sma_50 else "BEAR"
        d1_trend = "BULL" if current_price > sma_50 else "BEAR"
        
        recent_high = max([x["high"] for x in valid_data[-10:]])
        recent_low = min([x["low"] for x in valid_data[-10:]])
        
        return {
            "price": current_price,
            "h4": h4_trend,
            "d1": d1_trend,
            "high": recent_high,
            "low": recent_low,
            "chart_data": valid_data[-30:] # છેલ્લા 30 કેન્ડલ ચાર્ટ માટે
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

    # ટ્રેડિંગ લોજિક
    if h4_trend == "BULL":
        entry = current_price
        sl = recent_low
        tp1 = current_price + (recent_high - recent_low) * 0.5
        tp2 = current_price + (recent_high - recent_low) * 1.0
    else: 
        entry = current_price
        sl = recent_high
        tp1 = current_price - (recent_high - recent_low) * 0.5
        tp2 = current_price - (recent_high - recent_low) * 1.0

    color_h4 = "green" if h4_trend == "BULL" else "red"
    color_d1 = "green" if d1_trend == "BULL" else "red"

    # Row 1: Trends
    st.markdown(f'<div class="row">{card("H4 Trend", h4_trend, color_h4)}{card("D1 Trend", d1_trend, color_d1)}</div>', unsafe_allow_html=True)

    # Row 2: Levels
    st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP 1", fmt(tp1), "green")}{card("TP 2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)

    st.caption(f"Last update: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · Symbol: {SYMBOL}")

    # ==========================================
    # 📈 લાઈવ ચાર્ટ (Candlestick Chart)
    # ==========================================
    st.markdown("### 📈 Live Market Chart (Last 30 Hours)")
    
    chart_data = data["chart_data"]
    times = [x["time"] for x in chart_data]
    
    fig = go.Figure(data=[go.Candlestick(
        x=times,
        open=[x["open"] for x in chart_data],
        high=[x["high"] for x in chart_data],
        low=[x["low"] for x in chart_data],
        close=[x["close"] for x in chart_data],
        increasing_line_color='#10B981', # લીલો (BULL)
        decreasing_line_color='#EF4444'  # લાલ (BEAR)
    )])
    
    # ચાર્ટનો લુક સેટ કરો
    fig.update_layout(
        template="plotly_dark", 
        xaxis_rangeslider_visible=False,
        margin=dict(l=10, r=10, t=10, b=10),
        height=400,
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)'
    )
    
    # Entry, SL, TP ની લાઈન ચાર્ટ પર દોરો
    fig.add_hline(y=entry, line_dash="dash", line_color="#FFD700", annotation_text="ENTRY")
    fig.add_hline(y=sl, line_dash="dash", line_color="#EF4444", annotation_text="SL")
    fig.add_hline(y=tp1, line_dash="dash", line_color="#10B981", annotation_text="TP1")
    fig.add_hline(y=tp2, line_dash="dash", line_color="#10B981", annotation_text="TP2")

    st.plotly_chart(fig, use_container_width=True)

if st.button("🔄 Refresh now"):
    st.cache_data.clear()
    st.rerun()
