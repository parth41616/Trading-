import streamlit as st
import requests
import pandas as pd

st.set_page_config(page_title="Gold Perfect Signal Dashboard", layout="centered")

# ---------------- CSS ----------------
st.markdown("""
<style>
.card { background-color: #111827; padding: 10px; border-radius: 8px; text-align: center; flex: 1; }
.label { color: #9CA3AF; font-size: 12px; }
.value { font-size: 16px; font-weight: bold; margin-top: 4px; }
.red { color: #EF4444; } .green { color: #10B981; } .gold { color: #FFD700; } .gray { color: #9CA3AF; }
.warning-box { background-color: #78350f; border: 1px solid #f59e0b; padding: 15px; border-radius: 8px; text-align: center; margin: 10px 0; color: #fcd34d; font-weight: bold;}
.row { display: flex; justify-content: space-between; gap: 10px; margin-top: 10px; }
</style>
""", unsafe_allow_html=True)

def card(label, value, color):
    return f'<div class="card"><div class="label">{label}</div><div class="value {color}">{value}</div></div>'

def fmt(v):
    try: return f"{float(v):.2f}"
    except: return "--"

# ---------------- RSI અને EMA ગણતરી માટે ફંક્શન ----------------
def calculate_rsi(prices, period=14):
    if len(prices) < period + 1:
        return 50
    deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
    gains = [d for d in deltas if d > 0]
    losses = [-d for d in deltas if d < 0]
    avg_gain = sum(gains[-period:]) / period if gains else 0
    avg_loss = sum(losses[-period:]) / period if losses else 0
    if avg_loss == 0:
        return 100
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def calculate_ema(prices, period):
    if len(prices) < period:
        return prices[-1]
    multiplier = 2 / (period + 1)
    ema = sum(prices[:period]) / period
    for p in prices[period:]:
        ema = (p - ema) * multiplier + ema
    return ema

# ---------------- ગોલ્ડ ડેટા ----------------
API_KEY = "API_KEY = "fd513a4322ea48e2b9be96cd2ad2e3c6"" # અહીં તમારી કી પેસ્ટ કરો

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
        
        # ઇન્ડિકેટર્સ
        rsi = calculate_rsi(closes)
        ema_20 = calculate_ema(closes, 20)
        ema_50 = calculate_ema(closes, 50)
        
        # સ્માર્ટ ટ્રેન્ડ લોજિક
        signal_text = "WAIT"
        signal_color = "gray"
        warning_text = None
        
        # 1. Early Warning (RSI આધારિત)
        if rsi > 70:
            warning_text = "⚠️ OVERBOUGHT: ભાવ ખૂબ ઉપર છે. ટૂંક સમયમાં BEAR ટ્રેન્ડ શરૂ થઈ શકે છે (10 પોઈન્ટ પહેલા વોર્નિંગ)."
        elif rsi < 30:
            warning_text = "⚠️ OVERSOLD: ભાવ ખૂબ નીચે છે. ટૂંક સમયમાં BULL ટ્રેન્ડ શરૂ થઈ શકે છે (10 પોઈન્ટ પહેલા વોર્નિંગ)."
            
        # 2. Perfect Signal (EMA + RSI કન્ફર્મેશન)
        if ema_20 > ema_50 and rsi > 50 and rsi < 70:
            signal_text = "STRONG BUY (BULL)"
            signal_color = "green"
        elif ema_20 < ema_50 and rsi < 50 and rsi > 30:
            signal_text = "STRONG SELL (BEAR)"
            signal_color = "red"
        elif ema_20 > ema_50:
            signal_text = "WEAK BULL (સાવચેત રહો)"
            signal_color = "green"
        elif ema_20 < ema_50:
            signal_text = "WEAK BEAR (સાવચેત રહો)"
            signal_color = "red"
            
        # ચાર્ટ ડેટા
        chart_df = pd.DataFrame({"Price": closes})
        
        return {
            "price": current_price, 
            "signal": signal_text, 
            "signal_color": signal_color,
            "warning": warning_text,
            "rsi": rsi,
            "chart_df": chart_df
        }, None
    except Exception as e:
        return None, str(e)

# ---------------- UI ----------------
st.title("🥇 Gold Perfect Signal")

gold_data, err = fetch_gold_data()

if err:
    st.error(err)
elif gold_data:
    price = gold_data["price"]
    signal = gold_data["signal"]
    color = gold_data["signal_color"]
    rsi = gold_data["rsi"]
    warning = gold_data["warning"]
    
    # Warning બતાવો (જો હોય તો)
    if warning:
        st.markdown(f'<div class="warning-box">{warning}</div>', unsafe_allow_html=True)
    
    # ટ્રેન્ડ કાર્ડ
    st.markdown(f'<div class="row">{card("AI Signal", signal, color)}{card("RSI", fmt(rsi), "gold" if 30 < rsi < 70 else "red")}</div>', unsafe_allow_html=True)
    
    # લેવલ્સ (ફક્ત BUY/SELL માં જ બતાવો)
    if "BUY" in signal:
        entry = price
        sl = entry * 0.995    # 0.5% નીચે SL
        tp1 = entry * 1.005   # 0.5% ઉપર TP1
        tp2 = entry * 1.010   # 1.0% ઉપર TP2
        st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    elif "SELL" in signal:
        entry = price
        sl = entry * 1.005    # 0.5% ઉપર SL
        tp1 = entry * 0.995   # 0.5% નીચે TP1
        tp2 = entry * 0.990   # 1.0% નીચે TP2
        st.markdown(f'<div class="row">{card("ENTRY", fmt(entry), "gold")}{card("SL", fmt(sl), "red")}{card("TP1", fmt(tp1), "green")}{card("TP2", fmt(tp2), "green")}</div>', unsafe_allow_html=True)
    else:
        st.info("હાલમાં કોઈ પક્કો સિગ્નલ નથી. માર્કેટની દિશા સ્પષ્ટ થાય ત્યાં સુધી રાહ જુઓ.")
    
    st.metric("વર્તમાન ભાવ (XAU/USD)", fmt(price))
    st.line_chart(gold_data["chart_df"], height=250, color="#FFD700")

if st.button("🔄 રિફ્રેશ કરો"):
    st.cache_data.clear()
    st.rerun()
