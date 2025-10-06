# signals.py
from __future__ import annotations
import pandas as pd
from indicators import ema, rsi, macd, session_vwap

from config import (
    RSI_LEN, EMA_FAST_5, EMA_SLOW_5, EMA_FAST_30, EMA_SLOW_30,
    MACD_FAST, MACD_SLOW, MACD_SIGNAL, MACD_HIST_SIGMA,
    VOL_MULTIPLIER_LAST_BAR
)

def compute_5min(df5: pd.DataFrame) -> pd.DataFrame:
    out = df5.copy()
    out["EMA_FAST"] = ema(out["close"], EMA_FAST_5)
    out["EMA_SLOW"] = ema(out["close"], EMA_SLOW_5)
    out["RSI"] = rsi(out["close"], RSI_LEN)
    m, s, h = macd(out["close"], MACD_FAST, MACD_SLOW, MACD_SIGNAL)
    out["MACD"] = m; out["MACD_SIGNAL"] = s; out["MACD_HIST"] = h
    out["VOL_AVG20"] = out["volume"].rolling(20, min_periods=20).mean()
    return out

def compute_30min(df30: pd.DataFrame) -> pd.DataFrame:
    out = df30.copy()
    out["EMA_FAST"] = ema(out["close"], EMA_FAST_30)
    out["EMA_SLOW"] = ema(out["close"], EMA_SLOW_30)
    return out

def decide_direction(df5: pd.DataFrame, df30: pd.DataFrame) -> tuple[str, str]:
    """
    Returns: ("long"|"short"|"neutral", reason)
    Rules:
      - Regime (30m): long if EMA50>EMA200, short if EMA50<EMA200
      - VWAP (session): long only above, short only below
      - Trigger (5m): EMA8/21 cross OR MACD cross with hist strength
      - RSI(7): >50 and rising for long; <50 and falling for short
      - Volume: last bar >= 1.2x avg20
    """
    if len(df5) < 60 or len(df30) < 220:
        return "neutral", "not enough bars (5m/30m)"

    f5, f30 = df5.iloc[-1], df30.iloc[-1]
    p5, p5_prev = df5.iloc[-1], df5.iloc[-2]

    # Regime (30m)
    regime_up   = f30["EMA_FAST"] > f30["EMA_SLOW"]
    regime_down = f30["EMA_FAST"] < f30["EMA_SLOW"]
    if not (regime_up or regime_down):
        return "neutral", "30m regime flat"

    # VWAP positioning
    vwap = session_vwap(df5)
    if pd.isna(vwap):
        return "neutral", "no vwap"
    above_vwap = f5["close"] > vwap

    # Triggers: EMA cross and MACD cross
    ema_cross_up   = (p5["EMA_FAST"] > p5["EMA_SLOW"]) and (df5["EMA_FAST"].iloc[-2] <= df5["EMA_SLOW"].iloc[-2])
    ema_cross_down = (p5["EMA_FAST"] < p5["EMA_SLOW"]) and (df5["EMA_FAST"].iloc[-2] >= df5["EMA_SLOW"].iloc[-2])

    macd_cross_up   = (p5["MACD"] > p5["MACD_SIGNAL"]) and (df5["MACD"].iloc[-2] <= df5["MACD_SIGNAL"].iloc[-2])
    macd_cross_down = (p5["MACD"] < p5["MACD_SIGNAL"]) and (df5["MACD"].iloc[-2] >= df5["MACD_SIGNAL"].iloc[-2])

    # MACD histogram strength relative to noise
    hist_std = df5["MACD_HIST"].tail(50).std()
    hist_std = hist_std if pd.notna(hist_std) and hist_std > 0 else 1e-6
    hist_up_ok = p5["MACD_HIST"] >  MACD_HIST_SIGMA * hist_std
    hist_dn_ok = p5["MACD_HIST"] < -MACD_HIST_SIGMA * hist_std

    # RSI slope
    rsi_up = (p5["RSI"] > 50) and (p5["RSI"] > df5["RSI"].iloc[-2])
    rsi_dn = (p5["RSI"] < 50) and (p5["RSI"] < df5["RSI"].iloc[-2])

    # Volume spike
    vol_ok = (p5["volume"] >= VOL_MULTIPLIER_LAST_BAR * (p5["VOL_AVG20"] or 1))

    # Long decision
    if regime_up and above_vwap and vol_ok and rsi_up and (ema_cross_up or (macd_cross_up and hist_up_ok)):
        return "long", "regime_up vwap_above rsi_up trigger_ok vol_ok"

    # Short decision
    if regime_down and (not above_vwap) and vol_ok and rsi_dn and (ema_cross_down or (macd_cross_down and hist_dn_ok)):
        return "short", "regime_down vwap_below rsi_dn trigger_ok vol_ok"

    return "neutral", "filters not aligned"
