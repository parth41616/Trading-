import streamlit as st
import requests
import pandas as pd
import yfinance as yf

st.set_page_config(page_title="Gold Macro + RSI Dashboard", layout="centered")

# ---------------- CSS ----------------
st.markdown("""
<style>
.card { background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1; }
.label { color: #9CA3AF; font-size: 12px; }
.value { font-size: 16px; font-weight: bold; margin-top: 4px; }
.red { color: #EF4444; } .green { color: #10B981; } .gold { color: #FFD700; } .gray { color: #9CA3AF; }
.warning-box { background-color: #78350f; border: 1px solid #f59e0b; padding: 15px; border-radius: 8px; text-align: center; margin: 10px 0; color: #fcd34d; font-weight: bold;}
.macro-box { background-color: #1f2937; padding: 10px; border-radius: 8px; text-align: center; margin-top: 10px; border: 1px solid #374151; }
.row { display: flex; justify-content: space-between; gap: 10px; margin-top: 10px; }
</style>
""", unsafe_allow_html=True)

def card(label, value, color):
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

def fmt(v):
    try: return f"{float(v):.2f}"
    except: return "--"

# ---------------- RSI અને EMA ----------------
def calculate_rsi(prices, period=14):
    if len(prices) < period + 1: return 50
    deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
    gains = [d for d in deltas if d > 0]
    losses = [-d for d in deltas if d < 0]
    avg_gain = sum(gains[-period:]) / period if gains else 0
    avg_loss = sum(losses[-period:]) / period if losses else 0
    if avg_loss == 0: return 100
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def calculate_ema(prices, period):
    if len(prices) < period: return prices[-1]
    multiplier = 2 / (period + 1)
    ema = sum(prices[:period]) / period
    for p in prices[period:]:
        ema = (p - ema) * multiplier + ema
    return ema

# ---------------- 🔥 1. ગોલ્ડ ડેટા (TwelveData) ----------------
API_KEY = "18bd0b49ce10477fa98851ad230d6678"

@st.cache_data(ttl=120)
def fetch_gold_data():
    url = f"https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=5min&outputsize=50&apikey={API_KEY}"
    try:
        res = requests.get(url, timeout=10).json()
        if "values" not in res:
            return None, f"API Error: {res.get('message', 'Limit Exceeded')}"
        
        values = res["values"][::-1]
        closes = [float(x["close"]) for x in values]
        current_price = closes[-1]
        
        rsi = calculate_rsi(closes)
        ema_20 = calculate_ema(closes, 20)
        ema_50 = calculate_ema(closes, 50)
        
        chart_df = pd.DataFrame({"Price": closes})
        
        return {
            "price": current_price, 
            "rsi": rsi,
            "ema_20": ema_20,
            "ema_50": ema_50,
            "chart_df": chart_df
        }, None
    except Exception as e:
        return None, str(e)

# ---------------- 🔥 2. મેક્રો ફિલ્ટર (DXY + Yield) ----------------
@st.cache_data(ttl=300)
def fetch_macro_data():
    try:
        # ડોલર ઇન્ડેક્સ (DXY)
        dxy = yf.Ticker("DX-Y.NYB").history(period="5d", interval="1h")
        dxy_now = float(dxy['Close'].iloc[-1])
        dxy_prev = float(dxy['Close'].iloc[-5])
        dxy_trend = "BULL" if dxy_now > dxy_prev else "BEAR"
        
        # US 10-Year Treasury Yield
        tnx = yf.Ticker("^TNX").history(period="5d", interval="1h")
        yield_now = float(tnx['Close'].iloc[-1])
        yield_prev = float(tnx['Close'].iloc[-5])
        yield_trend = "UP" if yield_now > yield_prev else "DOWN"
        
        return {
            "dxy_price": dxy_now,
            "dxy_trend": dxy_trend,
            "yield_price": yield_now,
            "yield_trend": yield_trend
        }, None
    except Exception as e:
        return {"dxy_price": 0, "dxy_trend": "N/A", "yield_price": 0, "yield_trend": "N/A"}, None

# ---------------- UI ----------------
st.title("🥇 Gold Macro + RSI Dashboard")

gold_data, err = fetch_gold_data()
macro, _ = fetch_macro_data()

if err:
    st.error(err)
elif gold_data:
    price = gold_data["price"]
    rsi = gold_data["rsi"]
    ema_20 = gold_data["ema_20"]
    ema_50 = gold_data["ema_50"]
    
    dxy_trend = macro["dxy_trend"]
    yield_trend = macro["yield_trend"]
    
    # 🔥 RSI મુજબ નિર્ણય
    if rsi > 70:
        rsi_signal = "SELL ⬇️ (ઓવરબોટ)"
        rsi_color = "red"
    elif rsi < 30:
        rsi_signal = "BUY ⬆️ (ઓવરસોલ્ડ)"
        rsi_color = "green"
    elif rsi > 50:
        rsi_signal = "BUY ⬆️ (મજબૂત)"
        rsi_color = "green"
    elif rsi < 50:
        rsi_signal = "SELL ⬇️ (નબળું)"
        rsi_color = "red"
    else:
        rsi_signal = "WAIT (સંતુલિત)"
        rsi_color = "gold"
    
    # 🔥 સ્માર્ટ સિગ્નલ લોજિક
    signal_text = "WAIT"
    signal_color = "gray"
    trend_dir = None
    warning_text = None
    macro_warning = None
    
    if rsi > 70:
        warning_text = "⚠️ OVERBOUGHT: ભાવ ખૂબ ઉપર છે. ટૂંક સમયમાં BEAR ટ્રેન્ડ શરૂ થઈ શકે છે."
    elif rsi < 30:
        warning_text = "⚠️ OVERSOLD: ભાવ ખૂબ નીચે છે. ટૂંક સમયમાં BULL ટ્રેન્ડ શરૂ થઈ શકે છે."
    
    macro_bearish_for_gold = (dxy_trend == "BULL" and yield_trend == "UP")
    macro_bullish_for_gold = (dxy_trend == "BEAR" and yield_trend == "DOWN")
    
    if macro_bearish_for_gold:
        macro_warning = "🚫 મેક્રો સોના વિરુદ્ધ છે: ડોલર મજબૂત + યીલ્ડ વધી રહ્યું છે. BUY ટાળો."
    elif macro_bullish_for_gold:
        macro_warning = "✅ મેક્રો સોનાની તરફેણમાં છે: ડોલર નબળો + યીલ્ડ ઘટી રહ્યું છે."
    
    if ema_20 > ema_50 and rsi > 55:
        if macro_bearish_for_gold:
            signal_text = "WAIT (મેક્રો વિરુદ્ધ)"
            signal_color = "gray"
            trend_dir = None
        else:
            signal_text = "STRONG BUY (BULL)"
            signal_color = "green"
            trend_dir = "BULL"
    elif ema_20 < ema_50 and rsi < 45:
        if macro_bullish_for_gold:
            signal_text = "WAIT (મેક્રો વિરુદ્ધ)"
            signal_color = "gray"
            trend_dir = None
        else:
            signal_text = "STRONG SELL (BEAR)"
            signal_color = "red"
            trend_dir = "BEAR"
    elif ema_20 > ema_50:
        signal_text = "WEAK BULL (સાવચેત)"
        signal_color = "green"
        trend_dir = "BULL"
    elif ema_20 < ema_50:
        signal_text = "WEAK BEAR (સાવચેત)"
        signal_color = "red"
        trend_dir = "BEAR"

    if warning_text:
        st.markdown(f'<div class="warning-box">{warning_text}</div>', unsafe_allow_html=True)
    if macro_warning:
        st.markdown(f'<div class="macro-box">{macro_warning}</div>', unsafe_allow_html=True)
    
    # ટ્રેન્ડ અને RSI કાર્ડ્સ (RSI માં BUY/SELL સાથે)
    st.markdown(
        f'<div class="row">'
        f'{card("AI Signal", signal_text, signal_color)}'
        f'{card(f"RSI ({fmt(rsi)})", rsi_signal, rsi_color)}'
        f'</div>', 
        unsafe_allow_html=True
    )
    
    # લેવલ્સ
    if trend_dir == "BULL":
        entry = price
        sl = entry * 0.995
        tp1 = entry * 1.005
        tp2 = entry * 1.010
        st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    elif trend_dir == "BEAR":
        entry = price
        sl = entry * 1.005
        tp1 = entry * 0.995
        tp2 = entry * 0.990
        st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    else:
        st.info("હાલમાં કોઈ પક્કો સિગ્નલ નથી. મેક્રો અને માર્કેટની દિશા સ્પષ્ટ થાય ત્યાં સુધી રાહ જુઓ.")
    
    # મેક્રો ડેટા
    st.markdown(f'<div class="row">{card("DXY Trend", dxy_trend, "green" if dxy_trend=="BEAR" else "red")}{card("Yield Trend", yield_trend, "green" if yield_trend=="DOWN" else "red")}</div>', unsafe_allow_html=True)
    
    st.metric("વર્તમાન ભાવ (XAU/USD)", fmt(price))
    st.line_chart(gold_data["chart_df"], height=250, color="#FFD700")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
