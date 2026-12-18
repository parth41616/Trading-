import requests
import pandas as pd
import numpy as np
import yfinance as yf
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import json
import os

# ---------------- 🔑 Telegram Config ----------------
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "YOUR_BOT_TOKEN_HERE")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "YOUR_CHAT_ID_HERE")

def send_telegram(message):
    if TELEGRAM_TOKEN == "YOUR_BOT_TOKEN_HERE" or TELEGRAM_CHAT_ID == "YOUR_CHAT_ID_HERE":
        print("⚠️ Telegram config missing")
        return False
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        r = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
        return r.status_code == 200
    except:
        return False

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

# ---------------- SMC Functions (Institutional) ----------------
def detect_liquidity_sweep(highs, lows, closes):
    """લિક્વિડિટી સ્વીપ: અગાઉના હાઈ/લો તોડ્યા પછી તરત પાછો ફર્યો"""
    if len(closes) < 10: return False, False
    rh = max(highs[-10:-2]); rl = min(lows[-10:-2])
    # બુલિશ સ્વીપ: નીચેનું લિક્વિડિટી તોડ્યું પણ પાછો ઉપર આવ્યો
    bullish_sweep = lows[-2] < rl and closes[-1] > rl
    # બેરિશ સ્વીપ: ઉપરનું લિક્વિડિટી તોડ્યું પણ પાછો નીચે આવ્યો
    bearish_sweep = highs[-2] > rh and closes[-1] < rh
    return bullish_sweep, bearish_sweep

def detect_displacement(highs, lows, closes):
    """ડિસ્પ્લેસમેન્ટ: મજબૂત ઇમ્પલ્સ મૂવ (સંસ્થાગત સહભાગિતા)"""
    if len(closes) < 3: return False, False
    # છેલ્લી કેન્ડલનું બોડી સાઈઝ તેની રેન્જના 70% થી વધુ હોય
    body = abs(closes[-1] - closes[-2])
    range_candle = highs[-1] - lows[-1]
    if range_candle == 0: return False, False
    strong_body = body / range_candle > 0.7
    # બુલિશ ડિસ્પ્લેસમેન્ટ: મજબૂત ગ્રીન કેન્ડલ
    bullish_disp = strong_body and closes[-1] > closes[-2]
    bearish_disp = strong_body and closes[-1] < closes[-2]
    return bullish_disp, bearish_disp

def detect_fvg(highs, lows, closes):
    """ફેર વેલ્યુ ગેપ: સળંગ 3 કેન્ડલમાં ગેપ"""
    if len(closes) < 3: return False, False
    bullish_fvg = highs[-3] < lows[-1]
    bearish_fvg = lows[-3] > highs[-1]
    return bullish_fvg, bearish_fvg

# ---------------- News & Session (Institutional Kill Zones) ----------------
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

def get_killzone():
    """સંસ્થાગત કિલ ઝોન (SMC સમય)"""
    hour = datetime.now(timezone.utc).hour
    # લંડન કિલ ઝોન: 07:00 - 10:00 UTC
    if 7 <= hour < 10:
        return "🇬🇧 લંડન કિલ ઝોન", "KILLZONE", "green"
    # ન્યૂયોર્ક કિલ ઝોન: 12:30 - 15:30 UTC
    elif 12 <= hour < 16:
        return "🇺🇸 ન્યૂયોર્ક કિલ ઝોન", "KILLZONE", "green"
    # એશિયન સેશન: ટ્રેડ ના કરો
    elif 0 <= hour < 7:
        return "🇯🇵 એશિયન સેશન", "AVOID", "gray"
    else:
        return "🌐 ઓફ-કિલઝોન", "AVOID", "gray"

# ---------------- Data Fetching ----------------
API_KEY = "295935f98e3448bf8a133beb172155ef"

def fetch_gold_data():
    url = f"https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=5min&outputsize=100&apikey={API_KEY}"
    try:
        res = requests.get(url, timeout=10).json()
        if "values" not in res:
            print("API Error:", res.get("message", "Unknown"))
            return None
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

        # SMC
        bull_sweep, bear_sweep = detect_liquidity_sweep(highs, lows, closes)
        bull_disp, bear_disp = detect_displacement(highs, lows, closes)
        bull_fvg, bear_fvg = detect_fvg(highs, lows, closes)

        return {
            "price": price, "rsi": rsi, "ema20": ema20, "ema50": ema50,
            "atr": atr, "adx": adx,
            "bull_smc": bull_sweep or bull_disp or bull_fvg,
            "bear_smc": bear_sweep or bear_disp or bear_fvg,
            "vol_ok": vol_ok
        }
    except Exception as e:
        print("Fetch error:", e)
        return None

def fetch_h4_d1():
    try:
        h4 = yf.Ticker("GC=F").history(period="5d", interval="1h")
        h4_trend = "BULL" if float(h4['Close'].ewm(span=20).mean().iloc[-1]) > float(h4['Close'].ewm(span=50).mean().iloc[-1]) else "BEAR" if not h4.empty else "N/A"
        d1 = yf.Ticker("GC=F").history(period="1mo", interval="1d")
        d1_trend = "BULL" if float(d1['Close'].ewm(span=20).mean().iloc[-1]) > float(d1['Close'].ewm(span=50).mean().iloc[-1]) else "BEAR" if not d1.empty else "N/A"
        return {"h4": h4_trend, "d1": d1_trend}
    except:
        return {"h4": "N/A", "d1": "N/A"}

def fetch_macro():
    try:
        dxy = yf.Ticker("DX-Y.NYB").history(period="5d", interval="1h")
        dxy_t = "BULL" if float(dxy['Close'].iloc[-1]) > float(dxy['Close'].iloc[-5]) else "BEAR"
        tnx = yf.Ticker("^TNX").history(period="5d", interval="1h")
        yld_t = "UP" if float(tnx['Close'].iloc[-1]) > float(tnx['Close'].iloc[-5]) else "DOWN"
        return {"dxy": dxy_t, "yield": yld_t}
    except:
        return {"dxy": "N/A", "yield": "N/A"}

# ---------------- Institutional Strategy Logic ----------------
def main():
    gold = fetch_gold_data()
    if not gold:
        print("❌ No data")
        return

    h4d1 = fetch_h4_d1()
    macro = fetch_macro()
    has_news = check_news()
    killzone_name, killzone_status, _ = get_killzone()

    price = gold["price"]; rsi = gold["rsi"]
    ema20 = gold["ema20"]; ema50 = gold["ema50"]
    atr = gold["atr"]; adx = gold["adx"]
    vol_ok = gold["vol_ok"]
    bull_smc = gold["bull_smc"]; bear_smc = gold["bear_smc"]
    h4_t = h4d1["h4"]; d1_t = h4d1["d1"]
    dxy_t = macro["dxy"]; yld_t = macro["yield"]

    # 🔥 સંસ્થાગત ફિલ્ટર્સ
    # 1. કિલ ઝોન જ હોવો જોઈએ (લંડન/ન્યૂયોર્ક)
    if killzone_status != "KILLZONE":
        print(f"⏸️ {killzone_name} - કિલ ઝોન નથી")
        return

    # 2. ન્યૂઝ બ્લોક
    if has_news:
        print("⏸️ High impact news - waiting")
        return

    # 3. ATR ખૂબ નાનું ના હોય
    if atr < 2.0:
        print("⏸️ ATR ખૂબ નાનું (બજાર સ્થિર)")
        return

    # 4. ટ્રેન્ડ કન્ફર્મેશન: H4 અને D1 એક જ દિશામાં
    if h4_t == "BULL" and d1_t == "BULL":
        trend_bias = "BULL"
    elif h4_t == "BEAR" and d1_t == "BEAR":
        trend_bias = "BEAR"
    else:
        print(f"⏸️ H4 ({h4_t}) અને D1 ({d1_t}) વિરોધાભાસ")
        return

    # સ્કોરિંગ (SMC + ઇન્ડિકેટર્સ + મેક્રો)
    buy_score = 0
    sell_score = 0

    if ema20 > ema50: buy_score += 1
    else: sell_score += 1

    if rsi > 50: buy_score += 1
    elif rsi < 50: sell_score += 1

    if h4_t == "BULL": buy_score += 1
    elif h4_t == "BEAR": sell_score += 1

    if d1_t == "BULL": buy_score += 1
    elif d1_t == "BEAR": sell_score += 1

    if dxy_t == "BEAR" and yld_t == "DOWN": buy_score += 1
    elif dxy_t == "BULL" and yld_t == "UP": sell_score += 1

    # SMC સ્કોર (સંસ્થાગત)
    if bull_smc: buy_score += 2  # SMC ને વધુ વજન
    if bear_smc: sell_score += 2

    if adx > 20:
        buy_score += 1; sell_score += 1

    if vol_ok:
        buy_score += 1; sell_score += 1

    # સિગ્નલ નિર્ણય
    signal_text = "WAIT"
    trend_dir = None

    if trend_bias == "BULL" and buy_score >= 6 and buy_score > sell_score:
        signal_text = "INSTITUTIONAL BUY (SMC)"
        trend_dir = "BULL"
    elif trend_bias == "BEAR" and sell_score >= 6 and sell_score > buy_score:
        signal_text = "INSTITUTIONAL SELL (SMC)"
        trend_dir = "BEAR"

    if not trend_dir:
        print(f"⏸️ No signal (Trend: {trend_bias}, BUY {buy_score} | SELL {sell_score})")
        return

    # ડુપ્લિકેટ ચેક
    history = load_history()
    now = datetime.now()
    for h in history[-5:]:
        try:
            t = datetime.strptime(h["time"], "%Y-%m-%d %H:%M:%S")
            if (now - t).total_seconds() < 300 and h["type"] == trend_dir:
                print("⏸️ Duplicate signal skipped")
                return
        except:
            continue

    # લેવલ્સ (SMC સ્ટાઈલ: સ્ટ્રક્ચરલ SL, લિક્વિડિટી ટાર્ગેટ)
    if trend_dir == "BULL":
        sl = price - (atr * 1.5)
        tp1 = price + (atr * 2.0)
        tp2 = price + (atr * 3.0)
    else:
        sl = price + (atr * 1.5)
        tp1 = price - (atr * 2.0)
        tp2 = price - (atr * 3.0)

    history.append({
        "time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "type": trend_dir,
        "entry": price, "sl": sl, "tp1": tp1, "tp2": tp2,
        "atr": atr, "result": "OPEN"
    })
    save_history(history)

    msg = (
        f"<b>🥇 GOLD {trend_dir} SIGNAL (SMC)</b>\n\n"
        f"📊 Type: <b>{signal_text}</b>\n"
        f"💰 Entry: <b>{price:.2f}</b>\n"
        f"🛑 SL: <b>{sl:.2f}</b>\n"
        f"🎯 TP1: <b>{tp1:.2f}</b>\n"
        f"🎯 TP2: <b>{tp2:.2f}</b>\n\n"
        f"📈 Score: BUY {buy_score} | SELL {sell_score}\n"
        f"🌍 {killzone_name}\n"
        f"⏰ Time: {now.strftime('%H:%M:%S')}"
    )
    if send_telegram(msg):
        print("✅ Signal sent to Telegram")
    else:
        print("❌ Telegram send failed")

if __name__ == "__main__":
    main()
