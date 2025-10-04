# risk_filters.py
from __future__ import annotations
from datetime import datetime
import pandas as pd
import pytz
import requests

from config import (
    TIMEZONE, FINNHUB_API_KEY, EARNINGS_AVOID_DAYS, MACRO_AVOID_DAYS,
    MIN_AVG_VOLUME, MIN_ATR_PCT
)
from indicators import atr, avg_volume

NY = pytz.timezone(TIMEZONE)

# --- helpers -----------------------------------------------------------------
def within_days(target_date: pd.Timestamp | None, days: int) -> bool:
    if target_date is None or pd.isna(target_date):
        return False
    now = datetime.now(NY)
    return abs((target_date - now).days) <= max(days, 0)

# --- earnings via Finnhub ----------------------------------------------------
def fetch_next_earnings_finnhub(symbol: str) -> pd.Timestamp | None:
    """
    Tries Finnhub per-stock earnings endpoint. Returns next earnings date (NY tz) or None.
    """
    if not FINNHUB_API_KEY:
        return None
    try:
        url = "https://finnhub.io/api/v1/stock/earnings"
        r = requests.get(url, params={"symbol": symbol, "token": FINNHUB_API_KEY}, timeout=15)
        if r.status_code != 200:
            return None
        items = r.json() or []
        if not items:
            return None
        df = pd.DataFrame(items)
        if "date" not in df.columns:
            return None
        df["date"] = pd.to_datetime(df["date"], errors="coerce") \
                        .dt.tz_localize("UTC").dt.tz_convert(NY)
        today = pd.Timestamp.now(NY).normalize()
        next_e = df.loc[df["date"] >= today, "date"].min()
        if pd.isna(next_e):
            return None
        return next_e
    except Exception:
        return None

# --- macro calendar from local csv ------------------------------------------
def macro_block_date_range(econ_csv_path: str = "data/calendars/econ_events.csv") -> list[tuple[pd.Timestamp, str]]:
    """
    Read macro events CSV with columns: date, event
    Returns list of (timestamp, event) in NY timezone.
    """
    try:
        df = pd.read_csv(econ_csv_path)
        df["date"] = pd.to_datetime(df["date"], errors="coerce") \
                        .dt.tz_localize("UTC").dt.tz_convert(NY)
        df = df.dropna(subset=["date"])
        return list(df[["date", "event"]].itertuples(index=False, name=None))
    except Exception:
        return []

# --- public API --------------------------------------------------------------
def is_blocked_by_calendars(symbol: str) -> tuple[bool, str]:
    """
    True if we are inside the avoid window around earnings or a macro event.
    """
    e = fetch_next_earnings_finnhub(symbol)
    if e and within_days(e, EARNINGS_AVOID_DAYS):
        return True, f"Within {EARNINGS_AVOID_DAYS}d of earnings ({e.date()})"

    for d, ev in macro_block_date_range():
        if within_days(d, MACRO_AVOID_DAYS):
            return True, f"Within {MACRO_AVOID_DAYS}d of macro event: {ev} ({d.date()})"

    return False, ""

def passes_liquidity_vol_filters(df: pd.DataFrame) -> tuple[bool, str]:
    """
    Require minimum average volume and ATR% for last bar.
    """
    if df.empty or len(df) < 20:
        return False, "Insufficient bars for filters"

    last_close = float(df["close"].iloc[-1])
    a = atr(df, window=14).iloc[-1]
    atr_pct = float(a / last_close * 100.0) if last_close > 0 else 0.0
    avol = avg_volume(df, lookback=20)

    if avol < MIN_AVG_VOLUME:
        return False, f"Avg volume {avol:,.0f} < {MIN_AVG_VOLUME:,.0f}"
    if atr_pct < MIN_ATR_PCT:
        return False, f"ATR% {atr_pct:.2f}% < {MIN_ATR_PCT:.2f}%"

    return True, ""
