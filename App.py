import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import numpy as np
from datetime import datetime
import pytz
from streamlit_autorefresh import st_autorefresh
import yfinance as yf

# --- AUTO REFRESH (1 Minute) ---
st_autorefresh(interval=1 * 60 * 1000, limit=None, key="auto_refresh")

st.set_page_config(page_title="Gold AI (Pro Trader)", page_icon="🪙", layout="centered")
st.markdown("""
<style>
    .stApp { background-color: #111827; color: white; }
    .card { background-color: #1F2937; padding: 20px; border-radius: 15px; margin-bottom: 20px; border: 1px solid #374151; }
    .title { color: #FFD700; font-size: 24px; font-weight: bold; }
    .subtitle { color: #9CA3AF; font-size: 14px; }
    .alert-red { color: #EF4444; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="title">🪙 Gold AI (Pro Trader)</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Liquidity, HTF Trend & Risk Management</div>', unsafe_allow_html=True)

# --- DATA FETCH (Yahoo Finance) ---
def fetch_yahoo(symbol, interval, period):
    try:
        df = yf.download(symbol, period=period, interval=interval, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df
    except:
        return pd.DataFrame()

# --- PRO TRADER LOGIC ---
def get_pro_signal():
    # Default safe values (crash na thay)
    direction = "WAIT"
    confidence = 0
    entry = 0
    sl = 0
    tp1 = 0
    tp2 = 0
    reason = "System Safe Error"
    h4_trend = "N/A"
    d1_trend = "N/A"

    try:
        # 1. Data Fetch
        df_d1 = fetch_yahoo("XAUUSD=X", "1d", "1y")
        df_h4 = fetch_yahoo("XAUUSD=X", "1h", "1mo") # Yahoo ma direct 4H nathi, 1H thi adjust
        df_m15 = fetch_yahoo("XAUUSD=X", "15m", "5d")

        if df_d1.empty or df_h4.empty or df_m15.empty:
            return direction, confidence, entry, sl, tp1, tp2, "Data Error (Yahoo)", h4_trend, d1_trend

        # 2. HTF Trend (SMA 50 based)
        d1_sma = df_d1['Close'].rolling(window=50).mean()
        d1_trend = "UP" if df_d1['Close'].iloc[-1] > d1_sma.iloc[-1] else "DOWN"

        h4_sma = df_h4['Close'].rolling(window=50).mean()
        h4_trend = "UP" if df_h4['Close'].iloc[-1] > h4_sma.iloc[-1] else "DOWN"

        # 3. Liquidity Zones (Recent High/Low)
        current_price = round(float(df_m15['Close'].iloc[-1]), 2)
        recent_high = round(float(df_m15['High'].iloc[-20:].max()), 2)
        recent_low = round(float(df_m15['Low'].iloc[-20:].min()), 2)

        # 4. Pro Logic (Trend + Liquidity)
        if current_price > recent_high and h4_trend == "UP" and d1_trend == "UP":
            direction = "BUY"
            confidence = 90
            reason = "Bullish Liquidity Break (Trend Aligned)"
        elif current_price < recent_low and h4_trend == "DOWN" and d1_trend == "DOWN":
            direction = "SELL"
            confidence = 90
            reason = "Bearish Liquidity Break (Trend Aligned)"
        else:
            reason = "WAIT: Price inside range or HTF mismatch"

        # 5. Targets
        if direction == "BUY":
            sl = round(recent_low, 2)
            tp1 = round(current_price + (current_price - sl), 2)
            tp2 = round(current_price + (current_price - sl) * 1.5, 2)
        elif direction == "SELL":
            sl = round(recent_high, 2)
            tp1 = round(current_price - (sl - current_price), 2)
            tp2 = round(current_price - (sl - current_price) * 1.5, 2)

        return direction, confidence, current_price, sl, tp1, tp2, reason, h4_trend, d1_trend

    except Exception:
        return direction, confidence, entry, sl, tp1, tp2, reason, h4_trend, d1_trend

# --- APP UI ---
with st.spinner('Analyzing Liquidity & HTF Trends...'):
    direction, confidence, entry, sl, tp1, tp2, reason, h4_trend, d1_trend = get_pro_signal()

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
    <div style="display: flex; justify-content: space-between;"><span style="font-size: 18px; font-weight: bold; color: white;">⚡ Live Pro Signal</span></div>
    <div style="margin-top: 15px; background-color: #111827; padding: 15px; border-radius: 10px; text-align: center;">
        <span style="color: #9CA3AF; font-size: 14px;">Direction</span><br>
        <span style="color: {color}; font-size: 26px; font-weight: bold;">{direction}</span>
        <div style="color: #9CA3AF; font-size: 12px; margin-top: 5px;">{reason}</div>
    </div>
    
    <div style="display: flex; justify-content: space-between; gap: 10px; margin-top: 10px;">
        <div style="background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1;">
            <div style="color: #9CA3AF; font-size: 12px;">1H Trend</div>
            <div style="color: {'#10B981' if h4_trend == 'UP' else '#EF4444'}; font-size: 14px; font-weight: bold;">{h4_trend}</div>
        </div>
        <div style="background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1;">
            <div style="color: #9CA3AF; font-size: 12px;">D1 Trend</div>
            <div style="color: {'#10B981' if d1_trend == 'UP' else '#EF4444'}; font-size: 14px; font-weight: bold;">{d1_trend}</div>
        </div>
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
