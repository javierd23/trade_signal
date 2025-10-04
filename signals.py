# signals.py
from __future__ import annotations
import pandas as pd
from indicators import rsi, macd
from config import (
    RSI_WINDOW, MACD_FAST, MACD_SLOW, MACD_SIGNAL
)

def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds RSI, MACD, MACD_SIGNAL, MACD_HIST columns to a copy of df.
    Expects columns: open, high, low, close, volume
    """
    out = df.copy()
    out["RSI"] = rsi(out, window=RSI_WINDOW)
    macd_line, signal_line, hist = macd(out, fast=MACD_FAST, slow=MACD_SLOW, signal=MACD_SIGNAL)
    out["MACD"] = macd_line
    out["MACD_SIGNAL"] = signal_line
    out["MACD_HIST"] = hist
    return out

def signal_from_indicators(df: pd.DataFrame) -> str:
    """
    Stronger directional filter:
      - Require MACD cross AND MACD on the 'right' side of zero
      - Require some MACD_HIST strength (relative to recent stdev)
      - Tighten RSI extremes and require slope agreement
    Returns: 'bullish' | 'bearish' | 'neutral'
    """
    if len(df) < 60:
        return "neutral"

    last = df.iloc[-1]
    prev = df.iloc[-2]

    macd_cross_up   = (last["MACD"] > last["MACD_SIGNAL"]) and (prev["MACD"] <= prev["MACD_SIGNAL"])
    macd_cross_down = (last["MACD"] < last["MACD_SIGNAL"]) and (prev["MACD"] >= prev["MACD_SIGNAL"])

    # RSI extremes and slope (tighter)
    rsi_bounce_up   = (prev["RSI"] < 25) and (last["RSI"] > prev["RSI"])
    rsi_rollover_dn = (prev["RSI"] > 75) and (last["RSI"] < prev["RSI"])
    rsi_mid_up      = (last["RSI"] > 50) and (last["RSI"] > prev["RSI"])
    rsi_mid_dn      = (last["RSI"] < 50) and (last["RSI"] < prev["RSI"])

    # MACD zero-line regime filter
    macd_above_zero = last["MACD"] > 0
    macd_below_zero = last["MACD"] < 0

    # Require some histogram momentum relative to recent “noise”
    hist_std = df["MACD_HIST"].tail(50).std()
    hist_std = hist_std if pd.notna(hist_std) and hist_std > 0 else 1e-6
    hist_up_ok = last["MACD_HIST"] > 0.5 * hist_std
    hist_dn_ok = last["MACD_HIST"] < -0.5 * hist_std

    strong_up = macd_cross_up and macd_above_zero and hist_up_ok and (rsi_bounce_up or rsi_mid_up)
    strong_dn = macd_cross_down and macd_below_zero and hist_dn_ok and (rsi_rollover_dn or rsi_mid_dn)

    if strong_up:
        return "bullish"
    if strong_dn:
        return "bearish"
    return "neutral"

def fuse_with_news(tech_bias: str, news_bias: str) -> dict:
    """
    Combine technical + news into a final directional suggestion.
    """
    news_num = {"bullish": 1, "neutral": 0, "bearish": -1}[news_bias]
    tech_num = {"bullish": 1, "neutral": 0, "bearish": -1}[tech_bias]
    score = tech_num + news_num  # -2..+2

    if score >= 2:
        idea = "CALL (high)"
        horizon = "intraday to 1 week"
    elif score == 1:
        idea = "CALL (moderate)"
        horizon = "intraday / 2–3 days"
    elif score == 0:
        idea = "NEUTRAL / no-trade"
        horizon = "wait"
    elif score == -1:
        idea = "PUT (moderate)"
        horizon = "intraday / 2–3 days"
    else:  # -2
        idea = "PUT (high)"
        horizon = "intraday to 1 week"

    return {
        "tech_bias": tech_bias,
        "news_bias": news_bias,
        "direction": idea,
        "confidence_score": int(score),
        "suggested_horizon": horizon,
    }
