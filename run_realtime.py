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
from config import MIN_BARS, SIGNALS_CSV

EDUCATION_ONLY = "Education only — not financial advice."
logger = setup_logger()

def in_session_window(ts):
    """
    Trade only 09:40–11:30 and 14:00–15:55 ET to avoid open noise & midday chop.
    """
    t = ts.time()
    am_ok = time(9, 40) <= t <= time(11, 30)
    pm_ok = time(14, 0) <= t <= time(15, 55)
    return am_ok or pm_ok

def evaluate_symbol(symbol: str, duration: str = "2 D", barSize: str = "5 mins") -> dict | None:
    with IBData() as ibd:
        df = ibd.fetch_historical(symbol, duration=duration, barSize=barSize)

    if df.empty or len(df) < MIN_BARS:
        logger.info(f"{symbol}: insufficient data — {EDUCATION_ONLY}")
        return None

    # Liquidity/volatility filters
    ok_lv, why_lv = passes_liquidity_vol_filters(df)
    blocked, why_block = is_blocked_by_calendars(symbol)

    if not ok_lv:
        logger.info(f"{symbol}: NO-TRADE (filters) — {why_lv}")
        tech = "neutral"; news_class = "neutral"
        fused = {"direction": "NEUTRAL / no-trade", "confidence_score": 0, "suggested_horizon": "wait"}
    elif blocked:
        logger.info(f"{symbol}: NO-TRADE (risk window) — {why_block}")
        tech = "neutral"; news_class = "neutral"
        fused = {"direction": "NO-TRADE (risk window)", "confidence_score": 0, "suggested_horizon": "wait"}
    else:
        dfI = compute_indicators(df).dropna()
        tech = signal_from_indicators(dfI)

        news_df = fetch_company_news_finnhub(symbol)
        nscore = aggregate_news_bias(news_df)
        news_class = classify_news(nscore)

        fused = fuse_with_news(tech, news_class)

        # Time window gate
        if not in_session_window(now_ny()):
            fused = {"direction": "NEUTRAL / no-trade", "confidence_score": 0, "suggested_horizon": "wait"}

        # News gate: don't long into bearish news; don't short into bullish news
        if fused["direction"].startswith("CALL") and news_class == "bearish":
            fused = {"direction": "NEUTRAL / no-trade", "confidence_score": 0, "suggested_horizon": "wait"}
        elif fused["direction"].startswith("PUT") and news_class == "bullish":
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
        "note": EDUCATION_ONLY,
    }
    logger.info(
        f"{symbol} | px={row['price']} | tech={tech} | news={news_class} "
        f"| dir={row['direction']} | conf={row['confidence']} | horizon={row['horizon']}"
    )
    return row

if __name__ == "__main__":
    SYMBOLS = ["AAPL", "NVDA", "MSFT", "AMZN", "META"]
    Path("data/backtests").mkdir(parents=True, exist_ok=True)
    header = ["ts", "symbol", "price", "tech_bias", "news_bias", "direction", "confidence", "horizon", "note"]

    rows = []
    for s in SYMBOLS:
        r = evaluate_symbol(s)
        if r:
            rows.append(r)

    write_header = not Path(SIGNALS_CSV).exists()
    with open(SIGNALS_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        if write_header:
            w.writeheader()
        for r in rows:
            w.writerow(r)

    logger.info(f"Wrote {len(rows)} rows to {SIGNALS_CSV} — {EDUCATION_ONLY}")
