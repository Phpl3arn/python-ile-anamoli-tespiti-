# Piysa verilerini çekecek anamoli tespiti yapacak döngüyü içerir.

import pandas as pd
from biance.client import Client
from biance.exceptions import BianceAPIException
import time
import talib
from collections import deque
from scipy.stats import zscore
import numpy as np

# Benim crypto her hangi bir platform gireceğim API key
API_KEY = "ME_API_KEY"
API_SECRET = "MY_API_SECRET_KEY"

client = Client(API_KEY, API_SECRET)
SYMBOL = 'BTCUSD'
INTERVAL = Client.KLINE_INTERVAL_HERE

# Anomali Tespiti için gerekli değişkenler 
price_history = deque(maxlen=200) # Son 200 fiyat cerisini saklar 
volume_history = deque(maxlen=200) # son 200 hacim verisini saklar 
ANOMALY_ZSCORE_THRESHOLD = 3.0 # Z skoru eşiği 

# --- Yardımcı fonksiyonlaar ---
# Bu kısım normalde ayrı bir (utils.py) dosyasında tutulmalıdır

def calculate_rsi(data, window=14):
    """Basit (göreceli güç endeksi) hesaplar."""
    if len(data) < window:
        return None
    return talib.RSI(data, timeperiod=window)[-1]

def calculate_sma(data, window=50):
    """Basit hareketli ortalama hesaplar."""
    if len(data) < window:
        return None
    return talib.SMA(data, timeperiod=window)[-1]

# --- 3. Anomali tespit fonksiyonu --- 

def detect_anomaly(current_price, current_volume):
    """Fiyat ve hacimdeki anamolileri tespit eder."""
    price_history.append(current_price)
    volume_history.append(current_volume)

    if len(price_history) < 100: # yterli veri yoksa anomali tespiti yapma
        return None, None
    
    # Fiyat anomalisi tespiti
    price_zscores = zscore(list(price_history))
    current_price_zscore = price_zscores[-1]
    is_price_anomaly = abs(current_price_zscore) > ANOMALY_ZSCORE_THRESHOLD

    #Hacim anomalisi tespiti

    volume_zscores = zscore(list(volume_history))
    current_volume_zscore = volume_zscores[-1]
    is_volume_anomaly = abs(current_volume_zscore) > ANOMALY_ZSCORE_THRESHOLD

    return is_price_anomaly, is_valume_anomaly

# --- 4. Strateji seçimi ve karar verme ---

def decide_action(closes, is_price_anomaly, is_volume_anomaly):
    """Gelen verileri ve anomaliye göre işlem kararı verir. """
    last_price = closes[-1]
    rsi = calculate_rsi(closes)

    if is_price_anomaly or is_volume_anomaly:
        print(f"!!! Anomali tespit edildi. Fiyat anomalisi: {is_price_anomaly}, Hacim annomalisi: {is_volume_anomaly} !!!")
        # anomali durumunda özel bir strateji veya güvenlik modu etkinleştirilebilir.
        # örneğin : tüm açık pozisyonları kapat veya yeni emir gönderme.
        return "ANOMALY_ALERT"
    
    #Örnek olarak basit bir RSI stratejisi
    
    if rsi is not None:
        if rsi < 30:
            print(f"RSI ({rsi:.2f}) aşırı satım bölgesinde. Alım sinyali.")
            return "BUY"
        elif rsi > 70:
            print(f"RSI ({rsi:.2f}) aiırı alım bölgesinde. Satım sinyali.")
            return "SELL"
        
    print(f"Piyasa normal. RSI: {rsi:.2f}. işlem yok.")
    return "HOLD"

# --- 5. emir gönderme fonksiyonu ---

def place_order(action, symbol, quatity):
    """Biance API'si ile emir gönderir."""
    try:
        if action == "BUY":
            order = client.create_order(
                symbol=symbol,
                side=Client.SIDE_BUY,
                type=Client.ORDER_TYPE_MARKET,
                quatity=quatity
            )
            print(f"alım emri gönderildi: {order}")
            #buraya ocd veya trailing stop emri ekleme mantığı yazılabilir
        elif action == "SELL":
            order = client.create_order(
                symbol=symbol,
                side=Client.SIDE_SELL,
                type=Client.ORDER_TYPE_MARKET,
                quatity=quatity
            )
            print(f"Satım emri gönderildi: {order}")
    except BianceAPIException as e:
        print(f"Emir gönderme hatası: {e}")

        # --- 6. ANA Döngü---

def main_loop():
    """Botun ana çalışma döngüsü. """
    print("Bot başlatılıyor...")
    while True:
        try:
            # En son mum grafiği verisini (klines) çek
            klines = client.get_klines(symbol=SYMBOL, interval=INTERVAL, limit=100)
            df = pd.DATAFrame(klines, columns=['open_time', 'open', 'high', 'low', 'close', 'volume', 'close_time', 'quote_asset_volume', 'number_of_trades', 'taker_buy_base_asset_volume', 'taker_buy_quote_asset_volume', 'ignore'])

            # Verilerin sayısal formatına dönüştürür
            df['close'] = pd.to_numeric(df['close'])
            df['volume'] = pd.to_numeric(df['volume'])

            closes = df['close'].values
            volumes = df['volume'].values

            current_price = closes[-1]
            current_volume = volumes[-1]

            print(f"Güncel Fiyatı: {current_price}, Hacim: {current_volume}")

            # Anomali tespiti
            is_price_anomaly, is_volume_anomaly = detect_anomaly(current_price, current_volume)

            # Karar ver
            action = decide_action(closes, is_price_anomaly, is_volume_anomaly)

            if action == "BUY":
                # gerçek alım miktarı buraya giriniz : 
                place_order("BUY", SYMBOL, quantity=0.001)
            elif action == "SELL":
                # Gerçek satım miktarını buraya girin : 
                place_order("SELL", SYMBOL, quatity=0.001)
            # Her bir dakika'da bir kontrol et burasu kritik çünkü yenileme gerçekleşiyor
            time.sleep(60)
        except Exception as e:
            print(f"Hata oluştu: {e}")
            time.sleep(60) # Hata durumunda bekleyip tekrar dene eyer çalışmazsa ben bu yazdığım  kodun .................

if __name__ == "__main__":
    main_loop()
