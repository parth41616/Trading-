import requests

def fetch_signal(symbol: str):
    try:
        # Binance જાહેર K-line ઇન્ટરફેસ, 4 કલાકની લાઇન લો
        url = "https://api.binance.com/api/v3/klines"
        params = {"symbol": symbol, "interval": "4h", "limit": 50}
        r = requests.get(url, params=params, timeout=8)
        r.raise_for_status()
        klines = r.json()
        if not klines:
            return None, "ખાલી ડેટા પરત આવ્યો"

        closes = [float(k[4]) for k in klines]  # બંધ ભાવ
        current = closes[-1]
        sma20 = sum(closes[-20:]) / 20

        # સરળ ટ્રેન્ડ નિર્ણય
        trend = "BULL" if current > sma20 else "BEAR"
        # સરળ સપોર્ટ/રેઝિસ્ટન્સ (ફક્ત ઉદાહરણ, તમે જાતે સુધારી શકો)
        recent_high = max(float(k[2]) for k in klines[-20:])
        recent_low = min(float(k[3]) for k in klines[-20:])

        return {
            "h4Trend": trend,
            "d1Trend": trend,          # ફિલહાલ 4h થી અંદાજો
            "entry": current,
            "sl": recent_low,
            "tp1": recent_high,
            "tp2": current + (recent_high - current) * 1.5,
        }, None
    except Exception as e:
        return None, f"API નિષ્ફળ: {e}"
