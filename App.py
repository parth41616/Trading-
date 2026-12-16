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
.score-box { background-color: #1f2937; padding: 12px; border-radius: 8px; text-align: center; margin: 10px 0; border: 2px solid #FFD700; }
</style>
""", unsafe_allow_html=True)

def card(label, value, color):
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

def fmt(v):
    try: return f"{float(v):.2f}"
    except: return "--"

# ---------------- Signal History ----------------
HISTORY_FILE = "signal_history.json"

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    return []

def save_history(history):
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)

def record_signal(signal_type, entry, sl, tp1, tp2, atr):
    history = load_history()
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
        "type": signal_type,
        "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
        "atr": atr, "result": "OPEN"
    })
    save_history(history)

def update_results(current_price):
    history = load_history()
    updated = False
    for h in history:
        if h["result"] == "OPEN":
            if h["type"] == "BUY":
                if current_price >= h["tp1"]:
                    h["result"] = "WIN"; updated = True
                elif current_price <= h["sl"]:
                    h["result"] = "LOSS"; updated = True
            elif h["type"] == "SELL":
                if current_price <= h["tp1"]:
                    h["result"] = "WIN"; updated = True
                elif current_price >= h["sl"]:
                    h["result"] = "LOSS"; updated = True
    if updated:
        save_history(history)

# ---------------- Indicators ----------------
def calculate_ema(prices, period):
    if len(prices) < period: return prices[-1]
    m = 2 / (period + 1)
    ema = sum(prices[:period]) / period
    for p in prices[period:]:
        ema = (p - ema) * m + ema
    return ema

def calculate_rsi(prices, period=14):
    if len(prices) < period + 1: return 50
    deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
    gains = [d for d in deltas if d > 0]
    losses = [-d for d in deltas if d < 0]
    ag = sum(gains[-period:]) / period if gains else 0
    al = sum(losses[-period:]) / period if losses else 0
    if al == 0: return 100
    return 100 - (100 / (1 + ag / al))

def calculate_atr(highs, lows, closes, period=14):
    if len(closes) < period + 1: return 0
    trs = [max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])) for i in range(1, len(closes))]
    return sum(trs[-period:]) / period

def calculate_adx(highs, lows, closes, period=14):
    if len(closes) < period * 2: return 0
    pdm, mdm, trs = [], [], []
    for i in range(1, len(closes)):
        up = highs[i] - highs[i-1]
        dn = lows[i-1] - lows[i]
        pdm.append(up if (up > dn and up > 0) else 0)
        mdm.append(dn if (dn > up and dn > 0) else 0)
        trs.append(max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])))
    if sum(trs[-period:]) == 0: return 0
    pdi = 100 * (sum(pdm[-period:]) / sum(trs[-period:]))
    mdi = 100 * (sum(mdm[-period:]) / sum(trs[-period:]))
    return 100 * abs(pdi - mdi) / (pdi + mdi) if (pdi + mdi) != 0 else 0

def detect_sweep(highs, lows, closes):
    if len(closes) < 10: return False, False
    rh = max(highs[-10:-2]); rl = min(lows[-10:-2])
    return (lows[-2] < rl and closes[-1] > rl), (highs[-2] > rh and closes[-1] < rh)

def detect_fvg(highs, lows, closes):
    if len(closes) < 3: return False, False
    return (highs[-3] < lows[-1]), (lows[-3] > highs[-1])

# ---------------- News & Session ----------------
@st.cache_data(ttl=1800)
def check_news():
    try:
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
        root = ET.fromstring(requests.get(url, timeout=10).content)
        now = datetime.now(timezone.utc)
        for ev in root.findall('event'):
            c = ev.find('country'); im = ev.find('impact'); dt = ev.find('date')
            if c is not None and im is not None and dt is not None:
                if c.text == "USD" and im.text == "High" and dt.text:
                    try:
                        ed = datetime.strptime(dt.text, "%m-%d-%Y").replace(tzinfo=timezone.utc)
                        if now - timedelta(hours=2) <= ed <= now + timedelta(hours=12):
                            return True
                    except: pass
        return False
    except: return False

def get_session():
    hour = datetime.now(timezone.utc).hour
    if 8 <= hour < 16: return "🇬🇧 લંડન સેશન", "BEST", "green"
    elif 13 <= hour < 21: return "🇺🇸 ન્યૂયોર્ક સેશન", "BEST", "green"
    elif 0 <= hour < 8: return "🇯🇵 એશિયન સેશન", "LOW", "gold"
    else: return "🌐 ઓફ-સેશન", "LOW", "gray"

# ---------------- Data Fetching ----------------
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

        price = closes[-1]
        rsi = calculate_rsi(closes)
        ema20 = calculate_ema(closes, 20)
        ema50 = calculate_ema(closes, 50)
        atr = calculate_atr(highs, lows, closes)
        adx = calculate_adx(highs, lows, closes)

        avg_vol = sum(volumes[-20:]) / 20 if sum(volumes[-20:]) > 0 else 0
        cur_vol = volumes[-1] if volumes[-1] > 0 else avg_vol
        vol_ok = (cur_vol >= avg_vol * 1.3) if avg_vol > 0 else True

        bs, brs = detect_sweep(highs, lows, closes)
        bf, brf = detect_fvg(highs, lows, closes)

        chart_df = pd.DataFrame({"Price": closes})
        return {
            "price": price, "rsi": rsi, "ema20": ema20, "ema50": ema50,
            "atr": atr, "adx": adx, "chart_df": chart_df,
            "bull_smc": bs or bf, "bear_smc": brs or brf,
            "vol_ok": vol_ok
        }, None
    except Exception as e:
        return None, str(e)

@st.cache_data(ttl=300)
def fetch_h4_d1():
    try:
        h4 = yf.Ticker("GC=F").history(period="5d", interval="1h")
        h4_trend = "BULL" if float(h4['Close'].ewm(span=20).mean().iloc[-1]) > float(h4['Close'].ewm(span=50).mean().iloc[-1]) else "BEAR" if not h4.empty else "N/A"
        d1 = yf.Ticker("GC=F").history(period="1mo", interval="1d")
        d1_trend = "BULL" if float(d1['Close'].ewm(span=20).mean().iloc[-1]) > float(d1['Close'].ewm(span=50).mean().iloc[-1]) else "BEAR" if not d1.empty else "N/A"
        return {"h4": h4_trend, "d1": d1_trend}, None
    except: return {"h4": "N/A", "d1": "N/A"}, None

@st.cache_data(ttl=300)
def fetch_macro():
    try:
        dxy = yf.Ticker("DX-Y.NYB").history(period="5d", interval="1h")
        dxy_t = "BULL" if float(dxy['Close'].iloc[-1]) > float(dxy['Close'].iloc[-5]) else "BEAR"
        tnx = yf.Ticker("^TNX").history(period="5d", interval="1h")
        yld_t = "UP" if float(tnx['Close'].iloc[-1]) > float(tnx['Close'].iloc[-5]) else "DOWN"
        return {"dxy": dxy_t, "yield": yld_t}, None
    except: return {"dxy": "N/A", "yield": "N/A"}, None

# ---------------- UI ----------------
st.title("🥇 Gold Pro Dashboard")

gold, err = fetch_gold_data()
h4d1, _ = fetch_h4_d1()
macro, _ = fetch_macro()
has_news = check_news()
session_name, session_quality, _ = get_session()

if err:
    st.error(err)
elif gold:
    price = gold["price"]; rsi = gold["rsi"]
    ema20 = gold["ema20"]; ema50 = gold["ema50"]
    atr = gold["atr"]; adx = gold["adx"]
    vol_ok = gold["vol_ok"]
    bull_smc = gold["bull_smc"]; bear_smc = gold["bear_smc"]
    h4_t = h4d1["h4"]; d1_t = h4d1["d1"]
    dxy_t = macro["dxy"]; yld_t = macro["yield"]

    # RSI સિગ્નલ
    if rsi > 70: rsi_sig, rsi_col = "SELL ⬇️ (ઓવરબોટ)", "red"
    elif rsi < 30: rsi_sig, rsi_col = "BUY ⬆️ (ઓવરસોલ્ડ)", "green"
    elif rsi > 50: rsi_sig, rsi_col = "BUY ⬆️ (મજબૂત)", "green"
    elif rsi < 50: rsi_sig, rsi_col = "SELL ⬇️ (નબળું)", "red"
    else: rsi_sig, rsi_col = "WAIT", "gold"

    # 🔥 સ્કોરિંગ સિસ્ટમ
    buy_score = 0
    sell_score = 0

    # 1. EMA ક્રોસ
    if ema20 > ema50: buy_score += 1
    else: sell_score += 1

    # 2. RSI
    if rsi > 50: buy_score += 1
    elif rsi < 50: sell_score += 1

    # 3. H4 ટ્રેન્ડ
    if h4_t == "BULL": buy_score += 1
    elif h4_t == "BEAR": sell_score += 1

    # 4. D1 ટ્રેન્ડ
    if d1_t == "BULL": buy_score += 1
    elif d1_t == "BEAR": sell_score += 1

    # 5. મેક્રો
    if dxy_t == "BEAR" and yld_t == "DOWN": buy_score += 1
    elif dxy_t == "BULL" and yld_t == "UP": sell_score += 1

    # 6. સ્માર્ટ મની
    if bull_smc: buy_score += 1
    if bear_smc: sell_score += 1

    # 7. ADX
    if adx > 20:
        buy_score += 1
        sell_score += 1

    # 8. વોલ્યુમ
    if vol_ok:
        buy_score += 1
        sell_score += 1

    # 9. સેશન
    if session_quality == "BEST":
        buy_score += 1
        sell_score += 1

    # ફિલ્ટર: ન્યૂઝ અને લો-સેશન
    news_block = has_news
    session_block = session_quality == "LOW"

    signal_text = "WAIT"
    signal_color = "gray"
    trend_dir = None
    score_show = 0

    if news_block:
        signal_text = "WAIT (મોટા ન્યૂઝ)"
        signal_color = "gray"
    elif session_block:
        signal_text = "WAIT (લો સેશન)"
        signal_color = "gray"
    else:
        # સ્કોરિંગ નિર્ણય
        max_score = max(buy_score, sell_score)
        score_show = max_score

        if buy_score >= 6 and buy_score > sell_score:
            signal_text, signal_color, trend_dir = "STRONG BUY", "green", "BULL"
            sl_val = price - (atr * 1.5); tp1_val = price + (atr * 2.0); tp2_val = price + (atr * 3.0)
        elif sell_score >= 6 and sell_score > buy_score:
            signal_text, signal_color, trend_dir = "STRONG SELL", "red", "BEAR"
            sl_val = price + (atr * 1.5); tp1_val = price - (atr * 2.0); tp2_val = price - (atr * 3.0)
        elif buy_score >= 5 and buy_score > sell_score:
            signal_text, signal_color, trend_dir = "BUY (વધુ ભરોસાપાત્ર)", "green", "BULL"
            sl_val = price - (atr * 1.5); tp1_val = price + (atr * 2.0); tp2_val = price + (atr * 3.0)
        elif sell_score >= 5 and sell_score > buy_score:
            signal_text, signal_color, trend_dir = "SELL (વધુ ભરોસાપાત્ર)", "red", "BEAR"
            sl_val = price + (atr * 1.5); tp1_val = price - (atr * 2.0); tp2_val = price - (atr * 3.0)
        else:
            signal_text = "WAIT (સ્કોર ઓછો)"
            signal_color = "gold"

    # Signal સેવ કરો
    if trend_dir and ("BUY" in signal_text or "SELL" in signal_text):
        record_signal("BUY" if trend_dir == "BULL" else "SELL", price, sl_val, tp1_val, tp2_val, atr)

    update_results(price)
    history = load_history()

    # UI દેખાડો
    st.markdown(f'<div class="session-box">🌍 સેશન: {session_name} ({session_quality})</div>', unsafe_allow_html=True)

    st.markdown(f'<div class="row">{card("AI Signal", signal_text, signal_color)}{card(f"RSI ({fmt(rsi)})", rsi_sig, rsi_col)}</div>', unsafe_allow_html=True)

    st.markdown(f'<div class="score-box"><div class="label">કુલ સ્કોર</div><div style="font-size: 24px; color: #FFD700;">BUY: {buy_score} | SELL: {sell_score}</div><div style="font-size: 12px; color: #9CA3AF;">6+ સ્કોર = સિગ્નલ</div></div>', unsafe_allow_html=True)

    st.markdown(f'<div class="row">{card("ADX", fmt(adx), "green" if adx>25 else "gold")}{card("ATR", fmt(atr), "gold")}{card("H4", h4_t, "green" if h4_t=="BULL" else "red")}{card("D1", d1_t, "green" if d1_t=="BULL" else "red")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="row">{card("DXY", dxy_t, "red" if dxy_t=="BULL" else "green")}{card("Yield", yld_t, "red" if yld_t=="UP" else "green")}{card("Volume", "✅" if vol_ok else "❌", "green" if vol_ok else "red")}{card("SMC", "✅" if (bull_smc or bear_smc) else "❌", "green" if (bull_smc or bear_smc) else "gray")}</div>', unsafe_allow_html=True)

    if trend_dir:
        st.markdown(f'<div class="row">{card("ENTRY", fmt(price), "gold")}{card("SL", fmt(sl_val), "red")}{card("TP1", fmt(tp1_val), "green")}{card("TP2", fmt(tp2_val), "green")}</div>', unsafe_allow_html=True)
    else:
        st.info("લેવલ્સ બતાવવામાં આવ્યા નથી કારણ કે સિગ્નલ WAIT છે.")

    st.metric("વર્તમાન ભાવ (XAU/USD)", fmt(price))
    st.line_chart(gold["chart_df"], height=250, color="#FFD700")

# ---------------- Signal History ----------------
st.markdown("---")
st.markdown("### 📊 Signal History & Win Rate")

if history:
    total = len(history)
    wins = sum(1 for h in history if h["result"] == "WIN")
    losses = sum(1 for h in history if h["result"] == "LOSS")
    open_t = sum(1 for h in history if h["result"] == "OPEN")
    win_rate = (wins / (wins + losses) * 100) if (wins + losses) > 0 else 0

    col1, col2, col3, col4 = st.columns(4)
    with col1: st.markdown(f'<div class="stat-box"><div class="label">કુલ</div><div class="value gold">{total}</div></div>', unsafe_allow_html=True)
    with col2: st.markdown(f'<div class="stat-box"><div class="label">WIN</div><div class="value green">{wins}</div></div>', unsafe_allow_html=True)
    with col3: st.markdown(f'<div class="stat-box"><div class="label">LOSS</div><div class="value red">{losses}</div></div>', unsafe_allow_html=True)
    with col4: st.markdown(f'<div class="stat-box"><div class="label">વિન રેટ</div><div class="value gold">{win_rate:.1f}%</div></div>', unsafe_allow_html=True)

    st.markdown(f'<div class="stat-box">📌 ખુલ્લા ટ્રેડ: {open_t}</div>', unsafe_allow_html=True)

    st.markdown("#### તાજેતરના સિગ્નલ")
    df = pd.DataFrame(history[-10:])[["time", "type", "entry", "sl", "tp1", "tp2", "result"]]
    df.columns = ["સમય", "પ્રકાર", "Entry", "SL", "TP1", "TP2", "પરિણામ"]
    st.dataframe(df, use_container_width=True)
else:
    st.info("હજી કોઈ સિગ્નલ સેવ થયું નથી.")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
