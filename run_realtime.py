# run_realtime.py
from __future__ import annotations
import csv
from datetime import time
from pathlib import Path

from datasource_ib import IBData
from signals import compute_indicators, signal_from_indicators, fuse_with_news
from news import fetch_company_news_finnhub, aggregate_news_bias, classify_news
from risk_filters import is_blocked_by_calendars, passes_liquidity_vol_filters
from utils.timeutils import now_ny
from utils.logging_setup import setup_logger

# --- config knobs ---
try:
    # prefer pulling from config.py if present
    from config import (
        MIN_BARS, SIGNALS_CSV, HIST_DURATION, BAR_SIZE, TIMEZONE,  # new: HIST_DURATION, BAR_SIZE
        # optional: allow toggling the session window via .env / config
        ENFORCE_SESSION_WINDOW,
    )
except Exception:
    # safe fallbacks if your config.py hasn't been updated yet
    from config import MIN_BARS, SIGNALS_CSV, TIMEZONE
    HIST_DURATION = "3 D"
    BAR_SIZE = "5 mins"
    ENFORCE_SESSION_WINDOW = True

logger = setup_logger()
EDUCATION_ONLY = "Education only — not financial advice."

def in_session_window(ts) -> bool:
    """
    Trade only 09:40–11:30 and 14:00–15:55 ET (helps avoid open noise & midday chop).
    """
    t = ts.time()
    am_ok = time(9, 40) <= t <= time(11, 30)
    pm_ok = time(14, 0) <= t <= time(15, 55)
    return am_ok or pm_ok

def evaluate_symbol(symbol: str, duration: str = HIST_DURATION, barSize: str = BAR_SIZE) -> dict | None:
    """
    Pull latest history for `symbol`, apply filters & gates, and return a row dict for CSV.
    """
    reason = "ok"
    with IBData() as ibd:
        df = ibd.fetch_historical(symbol, duration=duration, barSize=barSize)

    if df.empty or len(df) < MIN_BARS:
        logger.info(f"{symbol}: insufficient data — {EDUCATION_ONLY}")
        return None

    # Liquidity/volatility filters (avg volume, ATR%)
    ok_lv, why_lv = passes_liquidity_vol_filters(df)
    if not ok_lv:
        reason = f"filters: {why_lv}"
        tech = "neutral"; news_class = "neutral"
        fused = {"direction": "NEUTRAL / no-trade", "confidence_score": 0, "suggested_horizon": "wait"}
    else:
        # Calendar blocks (earnings / macro dates within avoid windows)
        blocked, why_block = is_blocked_by_calendars(symbol)
        if blocked:
            reason = f"risk window: {why_block}"
            tech = "neutral"; news_class = "neutral"
            fused = {"direction": "NO-TRADE (risk window)", "confidence_score": 0, "suggested_horizon": "wait"}
        else:
            # Indicators
            dfI = compute_indicators(df).dropna()
            tech = signal_from_indicators(dfI)

            # News sentiment (same-day, weighted)
            news_df = fetch_company_news_finnhub(symbol)
            nscore = aggregate_news_bias(news_df)
            news_class = classify_news(nscore)

            fused = fuse_with_news(tech, news_class)

            # Session window gate (toggleable)
            if ENFORCE_SESSION_WINDOW and not in_session_window(now_ny()):
                reason = "session window"
                fused = {"direction": "NEUTRAL / no-trade", "confidence_score": 0, "suggested_horizon": "wait"}

            # News gate: don't long into bearish news; don't short into bullish news
            if fused["direction"].startswith("CALL") and news_class == "bearish":
                reason = "news gate (bearish vs CALL)"
                fused = {"direction": "NEUTRAL / no-trade", "confidence_score": 0, "suggested_horizon": "wait"}
            elif fused["direction"].startswith("PUT") and news_class == "bullish":
                reason = "news gate (bullish vs PUT)"
                fused = {"direction": "NEUTRAL / no-trade", "confidence_score": 0, "suggested_horizon": "wait"}

    last_close = float(df["close"].iloc[-1])
    row = {
        "ts": now_ny().isoformat(timespec="seconds"),
        "symbol": symbol,
        "price": f"{last_close:.2f}",
        "tech_bias": tech,
        "news_bias": news_class,
        "direction": fused.get("direction"),
        "confidence": fused.get("confidence_score"),
        "horizon": fused.get("suggested_horizon"),
        "reason": reason,
        "note": EDUCATION_ONLY,
    }
    logger.info(
        f"{symbol} | px={row['price']} | tech={tech} | news={news_class} | "
        f"dir={row['direction']} | conf={row['confidence']} | horizon={row['horizon']} | {reason}"
    )
    return row

if __name__ == "__main__":
    # Edit your default watchlist here if you like
    SYMBOLS = ["AAPL", "NVDA", "MSFT", "AMZN", "META"]

    Path("data/backtests").mkdir(parents=True, exist_ok=True)
    header = ["ts", "symbol", "price", "tech_bias", "news_bias", "direction", "confidence", "horizon", "reason", "note"]

    rows = []
    for s in SYMBOLS:
        r = evaluate_symbol(s)
        if r:
            rows.append(r)

    if not rows:
        logger.info(f"Wrote 0 rows to {SIGNALS_CSV} — {EDUCATION_ONLY}")
    else:
        write_header = not Path(SIGNALS_CSV).exists()
        with open(SIGNALS_CSV, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=header)
            if write_header:
                w.writeheader()
            for r in rows:
                w.writerow(r)
        logger.info(f"Wrote {len(rows)} rows to {SIGNALS_CSV} — {EDUCATION_ONLY}")

