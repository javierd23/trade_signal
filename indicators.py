# indicators.py
from __future__ import annotations
import numpy as np
import pandas as pd

def ema(s: pd.Series, span: int) -> pd.Series:
    return s.ewm(span=span, adjust=False).mean()

def rsi(series: pd.Series, length: int = 7) -> pd.Series:
    delta = series.diff()
    up = delta.clip(lower=0.0)
    dn = -delta.clip(upper=0.0)
    gain = up.rolling(length, min_periods=length).mean()
    loss = dn.rolling(length, min_periods=length).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def macd(close: pd.Series, fast=12, slow=26, signal=9):
    fast_ema = ema(close, fast)
    slow_ema = ema(close, slow)
    line = fast_ema - slow_ema
    signal_line = ema(line, signal)
    hist = line - signal_line
    return line, signal_line, hist

def atr(df: pd.DataFrame, window: int = 14) -> pd.Series:
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = np.maximum.reduce([
        (high - low).values,
        (high - prev_close).abs().values,
        (low - prev_close).abs().values
    ])
    tr = pd.Series(tr, index=df.index)
    return tr.rolling(window, min_periods=window).mean()

def session_vwap(df: pd.DataFrame) -> float:
    """
    Compute VWAP for the current session (based on the last row's date).
    """
    if df.empty: return np.nan
    last_day = df.index[-1].date()
    dfd = df[df.index.date == last_day]
    pv = (dfd["close"] * dfd["volume"]).cumsum()
    vv = dfd["volume"].cumsum().replace(0, np.nan)
    vwap_series = pv / vv
    return float(vwap_series.iloc[-1]) if len(vwap_series) else np.nan
