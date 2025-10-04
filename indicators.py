# indicators.py
from __future__ import annotations
import numpy as np
import pandas as pd

# --- Moving averages ---------------------------------------------------------
def sma(s: pd.Series, window: int) -> pd.Series:
    return s.rolling(window=window, min_periods=window).mean()

def ema(s: pd.Series, span: int) -> pd.Series:
    return s.ewm(span=span, adjust=False).mean()

# --- RSI (classic, Wilder-like approximation via rolling means) --------------
def rsi(df: pd.DataFrame, window: int = 14) -> pd.Series:
    """
    Expects columns: close
    Returns RSI in [0,100]
    """
    delta = df["close"].diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.rolling(window=window, min_periods=window).mean()
    avg_loss = loss.rolling(window=window, min_periods=window).mean()
    rs = avg_gain / avg_loss
    rsi_series = 100 - (100 / (1 + rs))
    return rsi_series

# --- MACD --------------------------------------------------------------------
def macd(df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9):
    """
    Returns (macd_line, signal_line, histogram)
    """
    m_fast = ema(df["close"], span=fast)
    m_slow = ema(df["close"], span=slow)
    macd_line = m_fast - m_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    hist = macd_line - signal_line
    return macd_line, signal_line, hist

# --- ATR ---------------------------------------------------------------------
def atr(df: pd.DataFrame, window: int = 14) -> pd.Series:
    """
    Average True Range. Expects columns: high, low, close
    Returns ATR in price units.
    """
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)

    tr = np.maximum.reduce([
        (high - low).values,
        (high - prev_close).abs().values,
        (low - prev_close).abs().values
    ])
    tr = pd.Series(tr, index=df.index)
    return tr.rolling(window=window, min_periods=window).mean()

# --- Volume helpers -----------------------------------------------------------
def avg_volume(df: pd.DataFrame, lookback: int = 20) -> float:
    """
    Average volume over lookback bars.
    """
    if len(df) >= lookback:
        return float(df["volume"].tail(lookback).mean())
    return float(df["volume"].mean())

def atr_pct(df: pd.DataFrame, window: int = 14) -> float:
    """
    ATR as a percent of last close (e.g., 0.75 -> 0.75%)
    """
    if df.empty:
        return 0.0
    a = atr(df, window=window).iloc[-1]
    last_close = float(df["close"].iloc[-1])
    if last_close <= 0:
        return 0.0
    return float(a / last_close * 100.0)