import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import numpy as np
from datetime import datetime
import pytz
from streamlit_autorefresh import st_autorefresh
import requests

# --- AUTO REFRESH (1 Minute) ---
st_autorefresh(interval=1 * 60 * 1000, limit=None, key="auto_refresh")

st.set_page_config(page_title="Gold AI (Real-Time)", page_icon="🪙", layout="centered")
st.markdown("""
<style>
    .stApp { background-color: #111827; color: white; }
    .card { background-color: #1F2937; padding: 20px; border-radius: 15px; margin-bottom: 20px; border: 1px solid #374151; }
    .title { color: #FFD700; font-size: 24px; font-weight: bold; }
    .subtitle { color: #9CA3AF; font-size: 14px; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="title">🪙 Gold AI (Real-Time)</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Exact Live Price & Trade Plan</div>', unsafe_allow_html=True)

# --- LIVE TRADE PLAN (Biquote - MT5 Feed) ---
def get_signal(force=False):
    direction = "WAIT"
    confidence = 0
    entry = 0
    sl = 0
    tp1 = 0
    tp2 = 0
    reason = "System Safe Error"

    try:
        # Biquote API (MT5 Feed)
        url = "https://api.biquote.io/ohlc/XAUUSD?interval=15m&limit=500"
        res = requests.get(url, timeout=10).json()
        
        if 'data' not in res or len(res['data']) < 50:
            return "WAIT", 0, 0, 0, 0, 0, "Data Error (Biquote)"

        df = pd.DataFrame(res['data'])
        df.columns = ['Time', 'Open', 'High', 'Low', 'Close', 'Volume']
        df['Time'] = pd.to_datetime(df['Time'])
        df.set_index('Time', inplace=True)
        df.sort_index(inplace=True)

        current_price = round(float(df['Close'].iloc[-1]), 2)
        recent_high = float(df['High'].iloc[-20:-1].max())
        recent_low = float(df['Low'].iloc[-20:-1].min())

        direction = "WAIT"
        confidence = 0
        reason = "No clear trend"

        # BoS Logic
        if current_price > recent_high:
            direction = "BUY"
            confidence = 85
            reason = f"Breakout Above {recent_high} (Bullish)"
        elif current_price < recent_low:
            direction = "SELL"
            confidence = 85
            reason = f"Breakout Below {recent_low} (Bearish)"
        elif force:
            if current_price > (recent_high + recent_low) / 2:
                direction = "BUY"
                confidence = 50
                reason = "Force Buy (Above Mid)"
            else:
                direction = "SELL"
                confidence = 50
                reason = "Force Sell (Below Mid)"

        # Targets
        if direction == "BUY":
            sl = round(recent_low, 2)
            tp1 = round(current_price + (current_price - sl), 2)
            tp2 = round(current_price + (current_price - sl) * 1.5, 2)
        elif direction == "SELL":
            sl = round(recent_high, 2)
            tp1 = round(current_price - (sl - current_price), 2)
            tp2 = round(current_price - (sl - current_price) * 1.5, 2)

        return direction, confidence, current_price, sl, tp1, tp2, reason

    except Exception:
        return direction, confidence, entry, sl, tp1, tp2, reason

# --- APP UI ---
st.markdown("### ⚡ Trade Control")
force_mode = st.checkbox("🔥 Force Signal (Instant Entry)")

with st.spinner('Fetching Live Price & Strategy...'):
    direction, confidence, entry, sl, tp1, tp2, reason = get_signal(force=force_mode)

# --- LIVE CHART ---
live_chart_html = """
<div class="tradingview-widget-container" style="height:200px;width:100%">
  <div class="tradingview-widget-container__widget"></div>
  <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-mini-symbol-overview.js" async>
  {"symbol": "OANDA:XAUUSD", "width": "100%", "height": "100%", "locale": "en", "dateRange": "1D", "colorTheme": "dark", "isTransparent": false, "autosize": true}
  </script>
</div>
"""
components.html(live_chart_html, height=200)

# --- SIGNAL CARD ---
color = '#10B981' if direction == 'BUY' else '#EF4444' if direction == 'SELL' else '#FFD700'

st.markdown(f"""
<div class="card">
    <div style="display: flex; justify-content: space-between;"><span style="font-size: 18px; font-weight: bold; color: white;">⚡ Live Trade Plan</span></div>
    <div style="margin-top: 15px; background-color: #111827; padding: 15px; border-radius: 10px; text-align: center;">
        <span style="color: #9CA3AF; font-size: 14px;">Direction</span><br>
        <span style="color: {color}; font-size: 26px; font-weight: bold;">{direction}</span>
        <div style="color: #9CA3AF; font-size: 12px; margin-top: 5px;">{reason}</div>
    </div>
    <div style="display: flex; justify-content: space-between; gap: 10px; margin-top: 10px;">
        <div style="background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1;">
            <div style="color: #9CA3AF; font-size: 12px;">ENTRY</div>
            <div style="color: #FFD700; font-size: 16px; font-weight: bold;">{entry if entry != 0 else '--'}</div>
        </div>
        <div style="background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1;">
            <div style="color: #9CA3AF; font-size: 12px;">SL</div>
            <div style="color: #EF4444; font-size: 16px; font-weight: bold;">{sl if sl != 0 else '--'}</div>
        </div>
        <div style="background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1;">
            <div style="color: #9CA3AF; font-size: 12px;">TP 1</div>
            <div style="color: #10B981; font-size: 16px; font-weight: bold;">{tp1 if tp1 != 0 else '--'}</div>
        </div>
        <div style="background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1;">
            <div style="color: #9CA3AF; font-size: 12px;">TP 2</div>
            <div style="color: #10B981; font-size: 16px; font-weight: bold;">{tp2 if tp2 != 0 else '--'}</div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)
