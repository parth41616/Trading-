import streamlit as st
import requests
import pandas as pd
import numpy as np
import yfinance as yf
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import json
import os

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
.session-box { background-color: #1e3a5f; border: 1px solid #3b82f6; padding: 12px; border-radius: 8px; text-align: center; margin: 10px 0; color: #93c5fd; font-weight: bold; }
.row { display: flex; justify-content: space-between; gap: 10px; margin-top: 10px; }
.stat-box { background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; border: 1px solid #374151; margin-top: 5px; }
</style>
""", unsafe_allow_html=True)

def card(label, value, color):
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

def fmt(v):
    try: return f"{float(v):.2f}"
    except: return "--"

# ---------------- Signal History (Persistence) ----------------
HISTORY_FILE = "signal_history.json"

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    return []

def save_history(history):
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)

def record_signal(signal_type, entry, sl, tp1, tp2, price, atr):
    """નવો સિગ્નલ સેવ કરો (જો પહેલેથી આ જ સિગ્નલ હોય તો નહીં)"""
    history = load_history()
    # છેલ્લા 5 મિનિટમાં આ જ પ્રકારનું સિગ્નલ હોય તો ડુપ્લિકેટ ના સેવ કરો
    now = datetime.now()
    for h in history[-5:]:
        try:
            t = datetime.strptime(h["time"], "%Y-%m-%d %H:%M:%S")
            if (now - t).total_seconds() < 300 and h["type"] == signal_type:
                return
        except:
            continue
    history.append({
        "time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "type": signal_type,  # BUY or SELL
        "entry": entry,
        "sl": sl,
        "tp1": tp1,
        "tp2": tp2,
        "price_at_signal": price,
        "atr": atr,
        "result": "OPEN"  # OPEN, WIN, LOSS
    })
    save_history(history)

def update_results(current_price):
    """ખુલ્લા સિગ્નલોને વર્તમાન ભાવ સાથે ચેક કરો અને WIN/LOSS નક્કી કરો"""
    history = load_history()
    updated = False
    for h in history:
        if h["result"] == "OPEN":
            if h["type"] == "BUY":
                if current_price >= h["tp1"]:
                    h["result"] = "WIN"
                    updated = True
                elif current_price <= h["sl"]:
                    h["result"] = "LOSS"
                    updated = True
            elif h["type"] == "SELL":
                if current_price <= h["tp1"]:
                    h["result"] = "WIN"
                    updated = True
                elif current_price >= h["sl"]:
                    h["result"] = "LOSS"
                    updated = True
    if updated:
        save_history(history)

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

# ---------------- 🔥 સ્માર્ટ મની ----------------
def detect_order_block(highs, lows, closes):
    if len(closes) < 20: return None, None
    ranges = [highs[i] - lows[i] for i in range(len(highs))]
    ob_idx = np.argmax(ranges[-20:])
    ob_high = highs[-20:][ob_idx]
    ob_low = lows[-20:][ob_idx]
    return ob_high, ob_low

def detect_liquidity_sweep(highs, lows, closes):
    if len(closes) < 10: return False, False
    recent_high = max(highs[-10:-2])
    recent_low = min(lows[-10:-2])
    bearish_sweep = highs[-2] > recent_high and closes[-1] < recent_high
    bullish_sweep = lows[-2] < recent_low and closes[-1] > recent_low
    return bullish_sweep, bearish_sweep

def detect_fvg(highs, lows, closes):
    if len(closes) < 3: return False, False
    bullish_fvg = highs[-3] < lows[-1]
    bearish_fvg = lows[-3] > highs[-1]
    return bullish_fvg, bearish_fvg

# ---------------- 🔥 1. Economic News Filter (AI માટે જ) ----------------
@st.cache_data(ttl=1800)
def check_high_impact_news():
    try:
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
        res = requests.get(url, timeout=10)
        root = ET.fromstring(res.content)
        now = datetime.now(timezone.utc)
        
        for event in root.findall('event'):
            def get_text(tag):
                el = event.find(tag)
                return el.text if el is not None and el.text is not None else ""
            
            country = get_text('country')
            impact = get_text('impact')
            date_str = get_text('date')
            
            if country == "USD" and impact == "High":
                try:
                    event_date = datetime.strptime(date_str, "%m-%d-%Y").replace(tzinfo=timezone.utc)
                    if now - timedelta(hours=2) <= event_date <= now + timedelta(hours=12):
                        return True
                except:
                    continue
        return False
    except:
        return False

# ---------------- 🔥 2. Session Filter ----------------
def get_active_session():
    now_utc = datetime.now(timezone.utc)
    hour = now_utc.hour
    if 8 <= hour < 16:
        return "🇬🇧 લંડન સેશન", "BEST", "green"
    elif 13 <= hour < 21:
        return "🇺🇸 ન્યૂયોર્ક સેશન", "BEST", "green"
    elif 0 <= hour < 8:
        return "🇯🇵 એશિયન સેશન", "LOW VOLATILITY", "gold"
    else:
        return "🌐 ઓફ-સેશન", "LOW VOLATILITY", "gray"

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
        volumes = [float(x.get("volume", 0)) if x.get("volume") else 0 for x in values]
        
        current_price = closes[-1]
        rsi = calculate_rsi(closes)
        ema_20 = calculate_ema(closes, 20)
        ema_50 = calculate_ema(closes, 50)
        atr = calculate_atr(highs, lows, closes)
        adx = calculate_adx(highs, lows, closes)
        
        avg_volume = sum(volumes[-20:]) / 20 if sum(volumes[-20:]) > 0 else 0
        current_volume = volumes[-1] if volumes[-1] > 0 else avg_volume
        volume_confirmed = (current_volume >= avg_volume * 1.5) if avg_volume > 0 else True
        
        ob_high, ob_low = detect_order_block(highs, lows, closes)
        bull_sweep, bear_sweep = detect_liquidity_sweep(highs, lows, closes)
        bull_fvg, bear_fvg = detect_fvg(highs, lows, closes)
        
        chart_df = pd.DataFrame({"Price": closes})
        
        return {
            "price": current_price, "rsi": rsi, "ema_20": ema_20, "ema_50": ema_50,
            "atr": atr, "adx": adx, "chart_df": chart_df,
            "ob_high": ob_high, "ob_low": ob_low,
            "bull_sweep": bull_sweep, "bear_sweep": bear_sweep,
            "bull_fvg": bull_fvg, "bear_fvg": bear_fvg,
            "volume_confirmed": volume_confirmed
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
    except:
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
    except:
        return {"dxy_trend": "N/A", "yield_trend": "N/A"}, None

# ---------------- UI ----------------
st.title("🥇 Gold Pro Dashboard")

gold_data, err = fetch_gold_data()
h4d1, _ = fetch_h4_d1_trend()
macro, _ = fetch_macro_data()
high_impact_news = check_high_impact_news()
session_name, session_quality, session_color = get_active_session()

if err:
    st.error(err)
elif gold_data:
    price = gold_data["price"]
    rsi = gold_data["rsi"]
    ema_20 = gold_data["ema_20"]
    ema_50 = gold_data["ema_50"]
    atr = gold_data["atr"]
    adx = gold_data["adx"]
    volume_confirmed = gold_data["volume_confirmed"]
    
    h4_trend = h4d1["h4_trend"]
    d1_trend = h4d1["d1_trend"]
    dxy_trend = macro["dxy_trend"]
    yield_trend = macro["yield_trend"]
    
    # RSI સિગ્નલ
    if rsi > 70: rsi_signal, rsi_color = "SELL ⬇️ (ઓવરબોટ)", "red"
    elif rsi < 30: rsi_signal, rsi_color = "BUY ⬆️ (ઓવરસોલ્ડ)", "green"
    elif rsi > 50: rsi_signal, rsi_color = "BUY ⬆️ (મજબૂત)", "green"
    elif rsi < 50: rsi_signal, rsi_color = "SELL ⬇️ (નબળું)", "red"
    else: rsi_signal, rsi_color = "WAIT (સંતુલિત)", "gold"
    
    signal_text = "WAIT"
    signal_color = "gray"
    trend_dir = None
    reasons = []
    
    h4_bull = (h4_trend == "BULL")
    macro_bull = (dxy_trend == "BEAR" and yield_trend == "DOWN")
    macro_bear = (dxy_trend == "BULL" and yield_trend == "UP")
    smart_money_bull = (gold_data["bull_sweep"] or gold_data["bull_fvg"])
    smart_money_bear = (gold_data["bear_sweep"] or gold_data["bear_fvg"])
    
    if adx < 20:
        reasons.append("ADX નીચું (ટ્રેન્ડ નથી)")
    if high_impact_news:
        reasons.append("મોટા ન્યૂઝ આવવાના છે")
    if session_quality == "LOW VOLATILITY":
        reasons.append("લો વોલેટિલિટી સેશન")
    if not volume_confirmed:
        reasons.append("વોલ્યુમ પુષ્ટિ નથી")
    
    if not reasons:
        if (h4_bull or macro_bull) and ema_20 > ema_50 and rsi > 50 and smart_money_bull:
            signal_text, signal_color, trend_dir = "STRONG BUY (SMC)", "green", "BULL"
            sl_val = price - (atr * 1.5); tp1_val = price + (atr * 2.0); tp2_val = price + (atr * 3.0)
        elif ((not h4_bull) or macro_bear) and ema_20 < ema_50 and rsi < 50 and smart_money_bear:
            signal_text, signal_color, trend_dir = "STRONG SELL (SMC)", "red", "BEAR"
            sl_val = price + (atr * 1.5); tp1_val = price - (atr * 2.0); tp2_val = price - (atr * 3.0)
        elif ema_20 > ema_50 and rsi > 50:
            signal_text, signal_color, trend_dir = "WEAK BULL (રાહ જુઓ)", "gold", None
        elif ema_20 < ema_50 and rsi < 50:
            signal_text, signal_color, trend_dir = "WEAK BEAR (રાહ જુઓ)", "gold", None

    # 🔥 જો STRONG સિગ્નલ આવે તો history માં સેવ કરો
    if trend_dir in ["BULL", "BEAR"] and "STRONG" in signal_text:
        record_signal(signal_text.split()[1], price, sl_val, tp1_val, tp2_val, price, atr)
    
    # ખુલ્લા સિગ્નલોના પરિણામ અપડેટ કરો
    update_results(price)
    history = load_history()
    
    # Session બતાવો
    st.markdown(f'<div class="session-box">🌍 હાલનું સેશન: {session_name} ({session_quality})</div>', unsafe_allow_html=True)
    
    if rsi > 70:
        st.markdown('<div class="warning-box">⚠️ OVERBOUGHT: ટૂંક સમયમાં BEAR શરૂ થઈ શકે છે.</div>', unsafe_allow_html=True)
    elif rsi < 30:
        st.markdown('<div class="warning-box">⚠️ OVERSOLD: ટૂંક સમયમાં BULL શરૂ થઈ શકે છે.</div>', unsafe_allow_html=True)
    
    if macro_bear:
        st.markdown('<div class="macro-box">🚫 મેક્રો સોના વિરુદ્ધ: ડોલર મજબૂત + યીલ્ડ UP. BUY ટાળો.</div>', unsafe_allow_html=True)
    elif macro_bull:
        st.markdown('<div class="macro-box">✅ મેક્રો સોનાની તરફેણમાં: ડોલર નબળો + યીલ્ડ DOWN.</div>', unsafe_allow_html=True)
    
    st.markdown(f'<div class="row">{card("AI Signal", signal_text, signal_color)}{card(f"RSI ({fmt(rsi)})", rsi_signal, rsi_color)}</div>', unsafe_allow_html=True)
    
    smc_bull_text = "✅" if smart_money_bull else "❌"
    smc_bear_text = "✅" if smart_money_bear else "❌"
    st.markdown(f'<div class="row">{card("Bull Sweep/FVG", smc_bull_text, "green" if smart_money_bull else "gray")}{card("Bear Sweep/FVG", smc_bear_text, "red" if smart_money_bear else "gray")}</div>', unsafe_allow_html=True)
    
    adx_color = "green" if adx > 25 else ("gold" if adx > 20 else "red")
    st.markdown(f'<div class="row">{card("ADX", fmt(adx), adx_color)}{card("ATR", fmt(atr), "gold")}{card("Volume OK", "✅" if volume_confirmed else "❌", "green" if volume_confirmed else "red")}{card("H4 Trend", h4_trend, "green" if h4_trend=="BULL" else "red")}</div>', unsafe_allow_html=True)
    
    if trend_dir == "BULL":
        st.markdown(f'<div class="row">{card("ENTRY", fmt(price), "gold")}{card("SL", fmt(sl_val), "red")}{card("TP1", fmt(tp1_val), "green")}{card("TP2", fmt(tp2_val), "green")}</div>', unsafe_allow_html=True)
    elif trend_dir == "BEAR":
        st.markdown(f'<div class="row">{card("ENTRY", fmt(price), "gold")}{card("SL", fmt(sl_val), "red")}{card("TP1", fmt(tp1_val), "green")}{card("TP2", fmt(tp2_val), "green")}</div>', unsafe_allow_html=True)
    else:
        st.info("લેવલ્સ બતાવવામાં આવ્યા નથી કારણ કે સિગ્નલ WAIT છે.")
    
    st.markdown(f'<div class="row">{card("DXY Trend", dxy_trend, "red" if dxy_trend=="BULL" else "green")}{card("Yield Trend", yield_trend, "red" if yield_trend=="UP" else "green")}</div>', unsafe_allow_html=True)
    
    st.metric("વર્તમાન ભાવ (XAU/USD)", fmt(price))
    st.line_chart(gold_data["chart_df"], height=250, color="#FFD700")

# ==========================================
# 📊 SIGNAL HISTORY STATS (જમણી બાજુ/નીચે)
# ==========================================
st.markdown("---")
st.markdown("### 📊 Signal History & Win Rate")

if history:
    total = len(history)
    wins = sum(1 for h in history if h["result"] == "WIN")
    losses = sum(1 for h in history if h["result"] == "LOSS")
    open_trades = sum(1 for h in history if h["result"] == "OPEN")
    win_rate = (wins / (wins + losses) * 100) if (wins + losses) > 0 else 0
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f'<div class="stat-box"><div class="label">કુલ સિગ્નલ</div><div class="value gold">{total}</div></div>', unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="stat-box"><div class="label">જીત (WIN)</div><div class="value green">{wins}</div></div>', unsafe_allow_html=True)
    with col3:
        st.markdown(f'<div class="stat-box"><div class="label">નુકસાન (LOSS)</div><div class="value red">{losses}</div></div>', unsafe_allow_html=True)
    with col4:
        st.markdown(f'<div class="stat-box"><div class="label">વિન રેટ</div><div class="value gold">{win_rate:.1f}%</div></div>', unsafe_allow_html=True)
    
    st.markdown(f'<div class="stat-box">📌 ખુલ્લા ટ્રેડ: {open_trades}</div>', unsafe_allow_html=True)
    
    st.markdown("#### તાજેતરના સિગ્નલ")
    df_history = pd.DataFrame(history[-10:]) # છેલ્લા 10
    df_history = df_history[["time", "type", "entry", "sl", "tp1", "tp2", "result"]]
    df_history.columns = ["સમય", "પ્રકાર", "Entry", "SL", "TP1", "TP2", "પરિણામ"]
    st.dataframe(df_history, use_container_width=True)
else:
    st.info("હજી સુધી કોઈ સિગ્નલ સેવ થયું નથી.")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
