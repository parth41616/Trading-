import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import numpy as np
from datetime import datetime
import pytz
from streamlit_autorefresh import st_autorefresh
import requests
import yfinance as yf

# --- AUTO REFRESH (1 Minute) ---
st_autorefresh(interval=1 * 60 * 1000, limit=None, key="auto_refresh")

# Tamari Twelve Data API Key
TWELVE_DATA_KEY = '4c470e5fed854bbaa4b4c3a38a11499e'

st.set_page_config(page_title="Gold AI (Ultimate)", page_icon="🪙", layout="centered")
st.markdown("""
<style>
    .stApp { background-color: #111827; color: white; }
    .card { background-color: #1F2937; padding: 20px; border-radius: 15px; margin-bottom: 20px; border: 1px solid #374151; }
    .title { color: #FFD700; font-size: 24px; font-weight: bold; }
    .subtitle { color: #9CA3AF; font-size: 14px; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="title">🪙 Gold AI (Ultimate API)</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Combined Fallback: Twelve > Biquote > Yahoo > Polygon > Finnhub</div>', unsafe_allow_html=True)

# --- SMART COMBINED FETCH (Fallback Logic) ---
def fetch_combined_data(symbol, interval, limit):
    # 1. Twelve Data (Tamari Key)
    try:
        url = f"https://api.twelvedata.com/time_series?symbol={symbol}&interval={interval}&outputsize={limit}&apikey={TWELVE_DATA_KEY}"
        res = requests.get(url, timeout=5).json()
        if res.get("status") != "error" and "values" in res:
            df = pd.DataFrame(res["values"])
            df = df.astype({'open': 'float', 'high': 'float', 'low': 'float', 'close': 'float'})
            df['datetime'] = pd.to_datetime(df['datetime'])
            df.set_index('datetime', inplace=True)
            df.sort_index(inplace=True)
            df.columns = ['Open', 'High', 'Low', 'Close', 'Volume']
            return df, "Twelve Data"
    except: pass

    # 2. Biquote (MT5 Feed)
    try:
        url = f"https://api.biquote.io/ohlc/{symbol}?interval={interval}&limit={limit}"
        res = requests.get(url, timeout=5).json()
        if 'data' in res and len(res['data']) > 0:
            df = pd.DataFrame(res['data'])
            df.columns = ['Time', 'Open', 'High', 'Low', 'Close', 'Volume']
            df['Time'] = pd.to_datetime(df['Time'])
            df.set_index('Time', inplace=True)
            df.sort_index(inplace=True)
            return df, "Biquote"
    except: pass

    # 3. Yahoo Finance
    try:
        yf_interval = "15m" if interval == "15min" else "1d"
        df = yf.download(f"{symbol}=X", period="60d", interval=yf_interval, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if not df.empty:
            return df[['Open', 'High', 'Low', 'Close', 'Volume']], "Yahoo"
    except: pass

    # 4. Polygon.io (Fakt Futures mate, free tier)
    try:
        # Polygon free tier ma Forex nathi, pan Futures (GC=F) male chhe
        url = f"https://api.polygon.io/v2/aggs/ticker/C:GC/range/15/minute/2023-01-01/2024-01-01?apiKey=DEMO"
        res = requests.get(url, timeout=5).json()
        if 'results' in res and len(res['results']) > 0:
            df = pd.DataFrame(res['results'])
            df.columns = ['Volume', 'Volume', 'Open', 'Close', 'High', 'Low', 'Time', 'Volume', 'VWAP']
            df['Time'] = pd.to_datetime(df['Time'], unit='ms')
            df.set_index('Time', inplace=True)
            return df[['Open', 'High', 'Low', 'Close', 'Volume']], "Polygon"
    except: pass

    return pd.DataFrame(), "All APIs Failed"

# --- PRO LOGIC ---
def get_pro_signal():
    direction = "WAIT"
    confidence = 0
    entry = 0
    sl = 0
    tp1 = 0
    tp2 = 0
    reason = "System Safe Error"
    h4_trend = "N/A"
    d1_trend = "N/A"
    data_source = "None"

    try:
        df_d1, src_d1 = fetch_combined_data("XAU/USD", "1day", 50)
        df_h4, src_h4 = fetch_combined_data("XAU/USD", "4h", 100)
        df_m15, src_m15 = fetch_combined_data("XAU/USD", "15min", 200)
        
        data_source = src_m15

        if df_d1.empty or df_h4.empty or df_m15.empty:
            return direction, confidence, entry, sl, tp1, tp2, "All APIs Failed", h4_trend, d1_trend, data_source

        # Trend Check
        d1_trend = "UP" if df_d1['Close'].iloc[-1] > df_d1['Close'].rolling(window=min(50, len(df_d1))).mean().iloc[-1] else "DOWN"
        h4_trend = "UP" if df_h4['Close'].iloc[-1] > df_h4['Close'].rolling(window=min(50, len(df_h4))).mean().iloc[-1] else "DOWN"

        current_price = round(float(df_m15['Close'].iloc[-1]), 2)
        recent_high = round(float(df_m15['High'].iloc[-20:].max()), 2)
        recent_low = round(float(df_m15['Low'].iloc[-20:].min()), 2)

        # Logic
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

        if direction == "BUY":
            sl = round(recent_low, 2)
            tp1 = round(current_price + (current_price - sl), 2)
            tp2 = round(current_price + (current_price - sl) * 1.5, 2)
        elif direction == "SELL":
            sl = round(recent_high, 2)
            tp1 = round(current_price - (sl - current_price), 2)
            tp2 = round(current_price - (sl - current_price) * 1.5, 2)

        return direction, confidence, current_price, sl, tp1, tp2, reason, h4_trend, d1_trend, data_source

    except Exception:
        return direction, confidence, entry, sl, tp1, tp2, reason, h4_trend, d1_trend, data_source

# --- APP UI ---
with st.spinner('Fetching from Combined APIs...'):
    direction, confidence, entry, sl, tp1, tp2, reason, h4_trend, d1_trend, data_source = get_pro_signal()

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
    <div style="display: flex; justify-content: space-between;">
        <span style="font-size: 18px; font-weight: bold; color: white;">⚡ Live Pro Signal</span>
        <span style="font-size: 12px; color: #9CA3AF;">Data: {data_source}</span>
    </div>
    <div style="margin-top: 15px; background-color: #111827; padding: 15px; border-radius: 8px; text-align: center;">
        <span style="color: #9CA3AF; font-size: 14px;">Direction</span><br>
        <span style="color: {color}; font-size: 26px; font-weight: bold;">{direction}</span>
        <div style="color: #9CA3AF; font-size: 12px; margin-top: 5px;">{reason}</div>
    </div>
    
    <div style="display: flex; justify-content: space-between; gap: 10px; margin-top: 10px;">
        <div style="background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1;">
            <div style="color: #9CA3AF; font-size: 12px;">H4 Trend</div>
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
