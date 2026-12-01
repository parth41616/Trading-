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

# --- DATA FETCH (Biquote) ---
def fetch_biquote(symbol, interval, limit):
    try:
        url = f"https://api.biquote.io/ohlc/{symbol}?interval={interval}&limit={limit}"
        res = requests.get(url, timeout=10).json()
        if 'data' not in res: return pd.DataFrame()
        df = pd.DataFrame(res['data'])
        df.columns = ['Time', 'Open', 'High', 'Low', 'Close', 'Volume']
        df['Time'] = pd.to_datetime(df['Time'])
        df.set_index('Time', inplace=True)
        df.sort_index(inplace=True)
        return df
    except:
        return pd.DataFrame()

# --- PRO TRADER LOGIC ---
def get_pro_signal():
    # 1. HTF Trend (H4 ane D1) mate data
    df_d1 = fetch_biquote("XAUUSD", "1d", 50)
    df_h4 = fetch_biquote("XAUUSD", "4h", 100)
    df_m15 = fetch_biquote("XAUUSD", "15m", 200)

    if df_d1.empty or df_h4.empty or df_m15.empty:
        return "WAIT", 0, 0, 0, 0, 0, "Data Error", "N/A", "N/A"

    # 2. D1 ane H4 Trend Check (Higher Timeframe)
    d1_trend = "UP" if df_d1['Close'].iloc[-1] > df_d1['SMA_50'].iloc[-1] else "DOWN"
    h4_trend = "UP" if df_h4['Close'].iloc[-1] > df_h4['SMA_50'].iloc[-1] else "DOWN"

    # 3. Liquidity Zones (Recent High/Low)
    recent_high = round(float(df_m15['High'].iloc[-20:].max()), 2)
    recent_low = round(float(df_m15['Low'].iloc[-20:].min()), 2)
    current_price = round(float(df_m15['Close'].iloc[-1]), 2)

    direction = "WAIT"
    confidence = 0
    reason = "Market condition not clear."
    
    # 4. Pro Logic (HTF Trend + Liquidity Break)
    if current_price > recent_high and h4_trend == "UP" and d1_trend == "UP":
        direction = "BUY"
        confidence = 90
        reason = f"Bullish Liquidity Break (H4 + D1 Trend Up)"
    elif current_price < recent_low and h4_trend == "DOWN" and d1_trend == "DOWN":
        direction = "SELL"
        confidence = 90
        reason = f"Bearish Liquidity Break (H4 + D1 Trend Down)"
    else:
        reason = f"WAIT: Price inside range or HTF mismatch"

    # 5. Targets (Liquidity based)
    if direction == "BUY":
        sl = round(recent_low, 2)
        tp1 = round(current_price + (current_price - sl), 2)
        tp2 = round(current_price + (current_price - sl) * 1.5, 2)
    elif direction == "SELL":
        sl = round(recent_high, 2)
        tp1 = round(current_price - (sl - current_price), 2)
        tp2 = round(current_price - (sl - current_price) * 1.5, 2)
    else:
        sl, tp1, tp2 = 0, 0, 0

    return direction, confidence, current_price, sl, tp1, tp2, reason, h4_trend, d1_trend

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

# --- NEWS ALERT (Optional) ---
@st.cache_data(ttl=3600)
def check_news():
    # Ahiya US High Impact News check kariye (ForexFactory)
    try:
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
        res = requests.get(url, timeout=10).json()
        for item in res:
            if item['country'] == 'USD' and item['impact'] == 'High':
                return True, item['title']
    except:
        pass
    return False, ""

news_alert, news_title = check_news()

if news_alert:
    st.markdown(f'<div class="card" style="border-color: #EF4444;"><span class="alert-red">🚨 HIGH IMPACT NEWS: {news_title}</span><br><span style="color: #9CA3AF; font-size:12px;">Pro Traders avoid trading during this time.</span></div>', unsafe_allow_html=True)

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
