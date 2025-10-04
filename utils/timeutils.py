# utils/timeutils.py
from __future__ import annotations
from datetime import datetime, time, timedelta
import pytz
from config import TIMEZONE

NY = pytz.timezone(TIMEZONE)

def now_ny() -> datetime:
    return datetime.now(NY)

def market_session_bounds(dt: datetime | None = None) -> tuple[datetime, datetime]:
    """
    Returns today's regular-hours (RTH) session bounds for NY time.
    (Simple: Mon–Fri 09:30–16:00, ignores holidays/halfdays)
    """
    dt = dt or now_ny()
    start = dt.replace(hour=9, minute=30, second=0, microsecond=0)
    end   = dt.replace(hour=16, minute=0, second=0, microsecond=0)
    return start, end

def is_market_open(dt: datetime | None = None) -> bool:
    dt = dt or now_ny()
    if dt.weekday() >= 5:  # Sat/Sun
        return False
    start, end = market_session_bounds(dt)
    return start <= dt <= end

def next_market_open(dt: datetime | None = None) -> datetime:
    dt = dt or now_ny()
    if dt.weekday() >= 5 or dt.time() >= time(16, 0):
        # move to next weekday
        d = dt + timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
        return d.replace(hour=9, minute=30, second=0, microsecond=0)
    # today but before open
    return dt.replace(hour=9, minute=30, second=0, microsecond=0)