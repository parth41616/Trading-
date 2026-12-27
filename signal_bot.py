import requests
import pandas as pd
import numpy as np
import yfinance as yf
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import json
import os

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "YOUR_BOT_TOKEN_HERE")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "YOUR_CHAT_ID_HERE")

def send_telegram(message):
    if TELEGRAM_TOKEN == "YOUR_BOT_TOKEN_HERE":
        return False
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        r = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
        return r.status_code == 200
    except:
        return False

HISTORY_FILE = "signal_history.json"

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    return []

def save_history(history):
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)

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

def detect_liquidity_sweep(highs, lows, closes):
    if len(closes) < 10: return False, False
    rh = max(highs[-10:-2]); rl = min(lows[-10:-2])
    return (lows[-2] < rl and closes[-1] > rl), (highs[-2] > rh and closes[-1] < rh)

def detect_displacement(highs, lows, closes):
    if len(closes) < 3: return False, False
    body = abs(closes[-1] - closes[-2])
    rng = highs[-1] - lows[-1]
    if rng == 0: return False, False
    strong = body / rng > 0.7
    return (strong and closes[-1] > closes[-2]), (strong and closes[-1] < closes[-2])

def detect_fvg(highs, lows, closes):
    if len(closes) < 3: return False, False
    return (highs[-3] < lows[-1]), (lows[-3] > highs[-1])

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
    hour = datetime.now(timezone.utc).hour
    if 7 <= hour < 10: return "🇬🇧 લંડન કિલ ઝોન", "KILLZONE"
    elif 12 <= hour < 16: return "🇺🇸 ન્યૂયોર્ક કિલ ઝોન", "KILLZONE"
    elif 0 <= hour < 7: return "🇯🇵 એશિયન સેશન", "AVOID"
    else: return "🌐 ઓફ-કિલઝોન", "AVOID"

API_KEY = "295935f98e3448bf8a133beb172155ef"

def fetch_gold_data():
    url = f"https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=15min&outputsize=100&apikey={API_KEY}"
    try:
        res = requests.get(url, timeout=10).json()
        if "values" not in res:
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
    except:
        return None

def fetch_h4_d1():
    try:
        h4 = yf.Ticker("GC=F").history(period="5d", interval="1h")
        h4_t = "BULL" if float(h4['Close'].ewm(span=20).mean().iloc[-1]) > float(h4['Close'].ewm(span=50).mean().iloc[-1]) else "BEAR" if not h4.empty else "N/A"
        d1 = yf.Ticker("GC=F").history(period="1mo", interval="1d")
        d1_t = "BULL" if float(d1['Close'].ewm(span=20).mean().iloc[-1]) > float(d1['Close'].ewm(span=50).mean().iloc[-1]) else "BEAR" if not d1.empty else "N/A"
        return {"h4": h4_t, "d1": d1_t}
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

def update_results(current_price):
    history = load_history()
    updated = False
    for h in history:
        if h["result"] == "OPEN":
            if h["type"] == "BUY":
                if current_price >= h["tp1"] + 0.50:
                    h["result"] = "WIN"; updated = True
                elif current_price <= h["sl"] - 0.50:
                    h["result"] = "LOSS"; updated = True
            elif h["type"] == "SELL":
                if current_price <= h["tp1"] - 0.50:
                    h["result"] = "WIN"; updated = True
                elif current_price >= h["sl"] + 0.50:
                    h["result"] = "LOSS"; updated = True
    if updated:
        save_history(history)

def main():
    gold = fetch_gold_data()
    if not gold:
        print("❌ No data"); return

    h4d1 = fetch_h4_d1()
    macro = fetch_macro()
    has_news = check_news()
    kz_name, kz_status = get_killzone()

    price = gold["price"]; rsi = gold["rsi"]
    ema20 = gold["ema20"]; ema50 = gold["ema50"]
    atr = gold["atr"]; adx = gold["adx"]; vol_ok = gold["vol_ok"]
    bull_smc = gold["bull_smc"]; bear_smc = gold["bear_smc"]
    h4_t = h4d1["h4"]; d1_t = h4d1["d1"]
    dxy_t = macro["dxy"]; yld_t = macro["yield"]

    # 🔥 નવું: NanQiao કાઉન્ટર-ટ્રેન્ડ લોજિક
    # જ્યારે RSI ખૂબ ઊંચું (ઓવરબોટ) અને ભાવ ખૂબ ઝડપથી વધ્યો હોય → SELL
    # જ્યારે RSI ખૂબ નીચું (ઓવરસોલ્ડ) અને ભાવ ખૂબ ઝડપથી ઘટ્યો હોય → BUY
    counter_trend_sell = (rsi > 72 and price > ema20 * 1.015)
    counter_trend_buy = (rsi < 28 and price < ema20 * 0.985)

    # 🔥 નવું: babala ઝડપી એક્ઝિટ (નાનું TP1)
    # 🔥 નવું: Amjad મોમેન્ટમ (RSI 55+/45-)

    # ફિલ્ટર્સ
    if kz_status != "KILLZONE":
        print(f"⏸️ {kz_name}"); return
    if has_news:
        print("⏸️ High impact news"); return
    if atr < 2.0:
        print("⏸️ ATR ખૂબ નાનું"); return

    # ટ્રેન્ડ બાયસ
    if h4_t == "BULL" and d1_t == "BULL":
        trend_bias = "BULL"
    elif h4_t == "BEAR" and d1_t == "BEAR":
        trend_bias = "BEAR"
    else:
        trend_bias = "MIXED"

    # 🔥 સ્કોરિંગ (Amjad મોમેન્ટમ + SMC)
    buy_score = 0; sell_score = 0
    if ema20 > ema50: buy_score += 1
    else: sell_score += 1
    if rsi > 55: buy_score += 1
    elif rsi < 45: sell_score += 1
    if h4_t == "BULL": buy_score += 1
    elif h4_t == "BEAR": sell_score += 1
    if d1_t == "BULL": buy_score += 1
    elif d1_t == "BEAR": sell_score += 1
    if dxy_t == "BEAR" and yld_t == "DOWN": buy_score += 1
    elif dxy_t == "BULL" and yld_t == "UP": sell_score += 1
    if bull_smc: buy_score += 2
    if bear_smc: sell_score += 2
    if vol_ok: buy_score += 1; sell_score += 1

    signal_text = "WAIT"; trend_dir = None

    # 🔥 NanQiao કાઉન્ટર-ટ્રેન્ડ સિગ્નલ (સૌથી પ્રથમ ચેક)
    if counter_trend_sell:
        signal_text = "NANQIAO COUNTER SELL"; trend_dir = "BEAR"
    elif counter_trend_buy:
        signal_text = "NANQIAO COUNTER BUY"; trend_dir = "BULL"
    # 🔥 Amjad મોમેન્ટમ સિગ્નલ
    elif trend_bias == "BULL" and buy_score >= 6 and buy_score > sell_score and bull_smc:
        signal_text = "AMJAD MOMENTUM BUY"; trend_dir = "BULL"
    elif trend_bias == "BEAR" and sell_score >= 6 and sell_score > buy_score and bear_smc:
        signal_text = "AMJAD MOMENTUM SELL"; trend_dir = "BEAR"

    if not trend_dir:
        print(f"⏸️ No signal (BUY {buy_score} | SELL {sell_score})"); return

    history = load_history()
    now = datetime.now()
    for h in history[-5:]:
        try:
            t = datetime.strptime(h["time"], "%Y-%m-%d %H:%M:%S")
            if (now - t).total_seconds() < 900 and h["type"] == trend_dir:
                print("⏸️ Duplicate"); return
        except: continue

    # 🔥 babala ઝડપી એક્ઝિટ: TP1 નાનું (ATR × 1.0), TP2 મોટું (ATR × 3.0)
    if trend_dir == "BULL":
        sl = price - (atr * 1.5)
        tp1 = price + (atr * 1.0)  # ઝડપી એક્ઝિટ
        tp2 = price + (atr * 3.0)  # મોટો ટાર્ગેટ
    else:
        sl = price + (atr * 1.5)
        tp1 = price - (atr * 1.0)
        tp2 = price - (atr * 3.0)

    history.append({
        "time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "type": trend_dir,
        "entry": price, "sl": sl, "tp1": tp1, "tp2": tp2,
        "atr": atr, "result": "OPEN"
    })
    save_history(history)

    msg = (
        f"<b>🥇 GOLD {trend_dir} SIGNAL</b>\n\n"
        f"📊 {signal_text}\n"
        f"💰 Entry: <b>{price:.2f}</b>\n"
        f"🛑 SL: <b>{sl:.2f}</b>\n"
        f"🎯 TP1: <b>{tp1:.2f}</b> (ઝડપી)\n"
        f"🎯 TP2: <b>{tp2:.2f}</b> (મોટો)\n\n"
        f"📈 BUY {buy_score} | SELL {sell_score}\n"
        f"🌍 {kz_name}\n"
        f"⏰ {now.strftime('%H:%M:%S')}"
    )
    if send_telegram(msg):
        print("✅ Signal sent")
    else:
        print("❌ Telegram failed")

if __name__ == "__main__":
    main()
