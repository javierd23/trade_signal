# risk_filters.py
from __future__ import annotations
from datetime import datetime, time
import pandas as pd
import pytz, requests

from config import (
    TIMEZONE, EARNINGS_AVOID_DAYS, FINNHUB_API_KEY,
    MIN_ATR_PCT, MIN_AVG_VOLUME, MIN_AVG_DOLLAR_VOL,
    MORNING_RELAX_FACTOR, MORNING_END
)
from indicators import atr

NY = pytz.timezone(TIMEZONE)

def within_days(ts: pd.Timestamp | None, days: int) -> bool:
    if ts is None or pd.isna(ts): return False
    now = datetime.now(NY)
    return abs((ts - now).days) <= max(0, days)

def fetch_next_earnings(symbol: str) -> pd.Timestamp | None:
    if not FINNHUB_API_KEY: return None
    try:
        url = "https://finnhub.io/api/v1/stock/earnings"
        r = requests.get(url, params={"symbol": symbol, "token": FINNHUB_API_KEY}, timeout=10)
        if r.status_code != 200: return None
        items = r.json() or []
        if not items: return None
        df = pd.DataFrame(items)
        if "date" not in df.columns: return None
        df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.tz_localize("UTC").dt.tz_convert(NY)
        today = pd.Timestamp.now(NY).normalize()
        nxt = df.loc[df["date"] >= today, "date"].min()
        return nxt if pd.notna(nxt) else None
    except Exception:
        return None

def is_blocked_by_earnings(symbol: str) -> tuple[bool, str]:
    ts = fetch_next_earnings(symbol)
    if ts and within_days(ts, EARNINGS_AVOID_DAYS):
        return True, f"Within {EARNINGS_AVOID_DAYS}d of earnings ({ts.date()})"
    return False, ""

def passes_intraday_quality(df5: pd.DataFrame) -> tuple[bool, str]:
    """
    Liquidity & volatility:
      - ATR% >= MIN_ATR_PCT
      - Dollar-volume per 5m bar >= MIN_AVG_DOLLAR_VOL  (preferred if >0)
        else shares per bar >= MIN_AVG_VOLUME
    Morning relax factor until MORNING_END.
    """
    if df5.empty or len(df5) < 20:
        return False, "Insufficient bars for filters"

    last_close = float(df5["close"].iloc[-1]) if len(df5) else 0.0
    a = atr(df5, 14).iloc[-1]
    atr_pct_val = float(a / last_close * 100.0) if last_close > 0 else 0.0

    avg_shares = float(df5["volume"].tail(20).mean())
    avg_dollar = avg_shares * last_close

    relax = 1.0
    try:
        hh, mm = map(int, MORNING_END.split(":"))
        if datetime.now(NY).time() < time(hh, mm):
            relax = MORNING_RELAX_FACTOR
    except Exception:
        pass

    min_atr = MIN_ATR_PCT * relax
    min_sh = MIN_AVG_VOLUME * relax
    min_dv = MIN_AVG_DOLLAR_VOL * relax

    if MIN_AVG_DOLLAR_VOL and MIN_AVG_DOLLAR_VOL > 0:
        if avg_dollar < min_dv:
            return False, f"Dollar volume ${avg_dollar:,.0f} < ${min_dv:,.0f}"
    else:
        if avg_shares < min_sh:
            return False, f"Avg volume {avg_shares:,.0f} < {min_sh:,.0f}"

    if atr_pct_val < min_atr:
        return False, f"ATR% {atr_pct_val:.2f}% < {min_atr:.2f}%"

    return True, ""
