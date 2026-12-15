import streamlit as st
import requests
import pandas as pd
import numpy as np
import yfinance as yf

st.set_page_config(page_title="Gold Pro Dashboard", layout="centered")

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

# ---------------- ઇન્ડિકેટર ફંક્શન્સ ----------------
def calculate_ema(prices, period):
    if len(prices) < period: return prices[-1]
    multiplier = 2 / (period + 1)
    ema = sum(prices[:period]) / period
    for p in prices[period:]:
        ema = (p - ema) * multiplier + ema
    return ema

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

def calculate_atr(highs, lows, closes, period=14):
    if len(closes) < period + 1: return 0
    trs = []
    for i in range(1, len(closes)):
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i-1]), abs(lows[i] - closes[i-1]))
        trs.append(tr)
    return sum(trs[-period:]) / period

def calculate_adx(highs, lows, closes, period=14):
    if len(closes) < period * 2: return 0
    plus_dm, minus_dm, trs = [], [], []
    for i in range(1, len(closes)):
        up_move = highs[i] - highs[i-1]
        down_move = lows[i-1] - lows[i]
        plus_dm.append(up_move if (up_move > down_move and up_move > 0) else 0)
        minus_dm.append(down_move if (down_move > up_move and down_move > 0) else 0)
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i-1]), abs(lows[i] - closes[i-1]))
        trs.append(tr)
    if sum(trs[-period:]) == 0: return 0
    plus_di = 100 * (sum(plus_dm[-period:]) / sum(trs[-period:]))
    minus_di = 100 * (sum(minus_dm[-period:]) / sum(trs[-period:]))
    dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di) if (plus_di + minus_di) != 0 else 0
    return dx

# ---------------- ડેટા ફેચિંગ ----------------
API_KEY = "295935f98e3448bf8a133beb172155ef"

@st.cache_data(ttl=120)
def fetch_gold_data():
    url = f"https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=5min&outputsize=100&apikey={API_KEY}"
    try:
        res = requests.get(url, timeout=10).json()
        if "values" not in res:
            return None, f"API Error: {res.get('message', 'Limit Exceeded')}"
        
        values = res["values"][::-1]
        closes = [float(x["close"]) for x in values]
        highs = [float(x["high"]) for x in values]
        lows = [float(x["low"]) for x in values]
        
        current_price = closes[-1]
        rsi = calculate_rsi(closes)
        ema_20 = calculate_ema(closes, 20)
        ema_50 = calculate_ema(closes, 50)
        atr = calculate_atr(highs, lows, closes)
        adx = calculate_adx(highs, lows, closes)
        
        chart_df = pd.DataFrame({"Price": closes})
        
        return {
            "price": current_price, "rsi": rsi, "ema_20": ema_20, "ema_50": ema_50,
            "atr": atr, "adx": adx, "chart_df": chart_df
        }, None
    except Exception as e:
        return None, str(e)

@st.cache_data(ttl=300)
def fetch_h4_d1_trend():
    try:
        h4 = yf.Ticker("GC=F").history(period="5d", interval="1h")
        if not h4.empty:
            h4_ema20 = float(h4['Close'].ewm(span=20, adjust=False).mean().iloc[-1])
            h4_ema50 = float(h4['Close'].ewm(span=50, adjust=False).mean().iloc[-1])
            h4_trend = "BULL" if h4_ema20 > h4_ema50 else "BEAR"
        else:
            h4_trend = "N/A"

        d1 = yf.Ticker("GC=F").history(period="1mo", interval="1d")
        if not d1.empty:
            d1_ema20 = float(d1['Close'].ewm(span=20, adjust=False).mean().iloc[-1])
            d1_ema50 = float(d1['Close'].ewm(span=50, adjust=False).mean().iloc[-1])
            d1_trend = "BULL" if d1_ema20 > d1_ema50 else "BEAR"
        else:
            d1_trend = "N/A"

        return {"h4_trend": h4_trend, "d1_trend": d1_trend}, None
    except Exception as e:
        return {"h4_trend": "N/A", "d1_trend": "N/A"}, None

@st.cache_data(ttl=300)
def fetch_macro_data():
    try:
        dxy = yf.Ticker("DX-Y.NYB").history(period="5d", interval="1h")
        dxy_now = float(dxy['Close'].iloc[-1])
        dxy_prev = float(dxy['Close'].iloc[-5])
        dxy_trend = "BULL" if dxy_now > dxy_prev else "BEAR"

        tnx = yf.Ticker("^TNX").history(period="5d", interval="1h")
        yield_now = float(tnx['Close'].iloc[-1])
        yield_prev = float(tnx['Close'].iloc[-5])
        yield_trend = "UP" if yield_now > yield_prev else "DOWN"

        return {"dxy_trend": dxy_trend, "yield_trend": yield_trend}, None
    except Exception as e:
        return {"dxy_trend": "N/A", "yield_trend": "N/A"}, None

# ---------------- UI ----------------
st.title("🥇 Gold Pro Dashboard")

gold_data, err = fetch_gold_data()
h4d1, _ = fetch_h4_d1_trend()
macro, _ = fetch_macro_data()

if err:
    st.error(err)
elif gold_data:
    price = gold_data["price"]
    rsi = gold_data["rsi"]
    ema_20 = gold_data["ema_20"]
    ema_50 = gold_data["ema_50"]
    atr = gold_data["atr"]
    adx = gold_data["adx"]
    
    h4_trend = h4d1["h4_trend"]
    d1_trend = h4d1["d1_trend"]
    dxy_trend = macro["dxy_trend"]
    yield_trend = macro["yield_trend"]
    
    # 🔥 RSI સિગ્નલ
    if rsi > 70: rsi_signal, rsi_color = "SELL ⬇️ (ઓવરબોટ)", "red"
    elif rsi < 30: rsi_signal, rsi_color = "BUY ⬆️ (ઓવરસોલ્ડ)", "green"
    elif rsi > 50: rsi_signal, rsi_color = "BUY ⬆️ (મજબૂત)", "green"
    elif rsi < 50: rsi_signal, rsi_color = "SELL ⬇️ (નબળું)", "red"
    else: rsi_signal, rsi_color = "WAIT (સંતુલિત)", "gold"
    
    # 🔥 સિગ્નલ લોજિક (દ્વિદિશાત્મક)
    signal_text = "WAIT"
    signal_color = "gray"
    trend_dir = None
    reasons = []
    
    h4_bull = (h4_trend == "BULL")
    macro_bull = (dxy_trend == "BEAR" and yield_trend == "DOWN")
    macro_bear = (dxy_trend == "BULL" and yield_trend == "UP")
    
    if adx < 20:
        reasons.append("ADX નીચું છે (ટ્રેન્ડ નથી)")
    
    if not reasons:
        if (h4_bull or macro_bull) and ema_20 > ema_50 and rsi > 50:
            signal_text, signal_color, trend_dir = "STRONG BUY (BULL)", "green", "BULL"
        elif ((not h4_bull) or macro_bear) and ema_20 < ema_50 and rsi < 50:
            signal_text, signal_color, trend_dir = "STRONG SELL (BEAR)", "red", "BEAR"
        elif ema_20 > ema_50:
            signal_text, signal_color, trend_dir = "WEAK BULL (સાવચેત)", "green", "BULL"
        elif ema_20 < ema_50:
            signal_text, signal_color, trend_dir = "WEAK BEAR (સાવચેત)", "red", "BEAR"
    else:
        signal_text = "WAIT: " + " | ".join(reasons)
        signal_color = "gray"
        trend_dir = None

    # ⚠️ ચેતવણી
    if rsi > 70:
        st.markdown('<div class="warning-box">⚠️ OVERBOUGHT: ટૂંક સમયમાં BEAR શરૂ થઈ શકે છે.</div>', unsafe_allow_html=True)
    elif rsi < 30:
        st.markdown('<div class="warning-box">⚠️ OVERSOLD: ટૂંક સમયમાં BULL શરૂ થઈ શકે છે.</div>', unsafe_allow_html=True)
    
    if macro_bear:
        st.markdown('<div class="macro-box">🚫 મેક્રો સોના વિરુદ્ધ: ડોલર મજબૂત + યીલ્ડ UP. BUY ટાળો.</div>', unsafe_allow_html=True)
    elif macro_bull:
        st.markdown('<div class="macro-box">✅ મેક્રો સોનાની તરફેણમાં: ડોલર નબળો + યીલ્ડ DOWN.</div>', unsafe_allow_html=True)
    
    # કાર્ડ્સ
    st.markdown(f'<div class="row">{card("AI Signal", signal_text, signal_color)}{card(f"RSI ({fmt(rsi)})", rsi_signal, rsi_color)}</div>', unsafe_allow_html=True)
    
    adx_color = "green" if adx > 25 else ("gold" if adx > 20 else "red")
    st.markdown(f'<div class="row">{card("ADX", fmt(adx), adx_color)}{card("ATR", fmt(atr), "gold")}{card("H4 Trend", h4_trend, "green" if h4_trend=="BULL" else "red")}{card("D1 Trend", d1_trend, "green" if d1_trend=="BULL" else "red")}</div>', unsafe_allow_html=True)
    
    # લેવલ્સ
    sl_price, tp1_price, tp2_price = 0, 0, 0
    entry = price
    if trend_dir == "BULL":
        sl = entry - (atr * 1.5)
        tp1 = entry + (atr * 2.0)
        tp2 = entry + (atr * 3.0)
        sl_price, tp1_price, tp2_price = sl, tp1, tp2
        st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    elif trend_dir == "BEAR":
        sl = entry + (atr * 1.5)
        tp1 = entry - (atr * 2.0)
        tp2 = entry - (atr * 3.0)
        sl_price, tp1_price, tp2_price = sl, tp1, tp2
        st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    else:
        st.info("લેવલ્સ બતાવવામાં આવ્યા નથી કારણ કે સિગ્નલ WAIT છે.")
    
    st.markdown(f'<div class="row">{card("DXY Trend", dxy_trend, "red" if dxy_trend=="BULL" else "green")}{card("Yield Trend", yield_trend, "red" if yield_trend=="UP" else "green")}</div>', unsafe_allow_html=True)
    
    st.metric("વર્તમાન ભાવ (XAU/USD)", fmt(price))
    st.line_chart(gold_data["chart_df"], height=250, color="#FFD700")

# ==========================================
# 💰 LOT SIZE / RISK CALCULATOR
# ==========================================
st.markdown("---")
st.markdown("### 💰 Lot Size & Profit/Loss Calculator")

col1, col2, col3 = st.columns(3)
with col1:
    account_balance = st.number_input("ખાતાની રકમ ($)", min_value=100.0, value=5000.0, step=100.0)
with col2:
    risk_percent = st.number_input("રિસ્ક %", min_value=0.1, max_value=10.0, value=1.0, step=0.1)
with col3:
    sl_points = st.number_input("SL અંતર (ડોલર/પોઈન્ટ)", min_value=0.5, value=float(round(atr * 1.5, 2)) if gold_data and atr > 0 else 5.0, step=0.5)

# XAU/USD લોટ ગણતરી: 1 લોટ = 100 ઔંસ, 1 ડોલર = $100 પ્રતિ લોટ
risk_amount = account_balance * (risk_percent / 100)
lot_size = risk_amount / (sl_points * 100)

# TP1 અને TP2 નું અંતર (ATR આધારિત 1:2 અને 1:3)
tp1_distance = sl_points * (2.0 / 1.5)  # 1:2 ગુણોત્તર
tp2_distance = sl_points * (3.0 / 1.5)  # 1:3 ગુણોત્તર

profit_tp1 = lot_size * 100 * tp1_distance
profit_tp2 = lot_size * 100 * tp2_distance
loss_sl = risk_amount

st.markdown(
    f"""
    <div class="macro-box">
        <div style="font-size: 16px; color: #FFD700; font-weight: bold;">સૂચિત લોટ સાઈઝ: {lot_size:.2f} લોટ</div>
        <div style="font-size: 13px; color: #10B981; margin-top: 6px;">
            ✅ TP1 પર નફો: +${profit_tp1:.2f} (1:2) <br>
            ✅ TP2 પર નફો: +${profit_tp2:.2f} (1:3)
        </div>
        <div style="font-size: 13px; color: #EF4444; margin-top: 6px;">
            ❌ SL પર નુકસાન: -${loss_sl:.2f} ({risk_percent}%)
        </div>
    </div>
    """, unsafe_allow_html=True
)

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
