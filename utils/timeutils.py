# utils/timeutils.py
from __future__ import annotations
from datetime import datetime, time
import pytz
from config import TIMEZONE, SESSION_AM_START, SESSION_AM_END, SESSION_PM_START, SESSION_PM_END

NY = pytz.timezone(TIMEZONE)

def now_ny() -> datetime:
    return datetime.now(NY)

def in_session_window(ts: datetime | None = None) -> bool:
    ts = ts or now_ny()
    t = ts.time()
    def to_time(s: str):
        h, m = map(int, s.split(":"))
        return time(h, m)
    am_ok = to_time(SESSION_AM_START) <= t <= to_time(SESSION_AM_END)
    pm_ok = to_time(SESSION_PM_START) <= t <= to_time(SESSION_PM_END)
    return am_ok or pm_ok
