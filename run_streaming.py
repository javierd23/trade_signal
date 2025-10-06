# run_streaming.py
from __future__ import annotations
import pandas as pd
from ib_insync import util
from datasource_ib import IBData
from signals import compute_indicators, signal_from_indicators, fuse_with_news
from news import fetch_company_news_finnhub, aggregate_news_bias, classify_news
from risk_filters import is_blocked_by_calendars, passes_liquidity_vol_filters
from utils.timeutils import is_market_open, now_ny
from utils.logging_setup import setup_logger
from config import MIN_BARS

logger = setup_logger()
EDUCATION_ONLY = "Education only — not financial advice."

def aggregate_to_minute(df5s: pd.DataFrame) -> pd.DataFrame:
    """
    Resample 5s bars to 1-minute OHLCV.
    Expects df5s index = datetime.
    """
    o = df5s["open"].resample("1min").first()
    h = df5s["high"].resample("1min").max()
    l = df5s["low"].resample("1min").min()
    c = df5s["close"].resample("1min").last()
    v = df5s["volume"].resample("1min").sum()
    df1 = pd.concat([o, h, l, c, v], axis=1)
    df1.columns = ["open", "high", "low", "close", "volume"]
    return df1.dropna()

def stream_symbol(symbol: str = "AAPL"):
    """
    Continuously listen to IB Gateway/TWS realtime bars for a symbol,
    aggregate into 1-minute candles, and emit signals.
    """
    ibd = IBData()
    bars, contract = ibd.fetch_realtime_bars(symbol)

    @bars.updateEvent
    def on_bar(bars, has_new_bar):
        df = util.df(bars)
        if df.empty:
            return
        df.rename(
            columns={
                "time": "datetime",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
            },
            inplace=True,
        )
        df["datetime"] = pd.to_datetime(df["datetime"])
        df.set_index("datetime", inplace=True)

        df1 = aggregate_to_minute(df)

        if len(df1) < MIN_BARS or not is_market_open():
            return

        # Apply liquidity/volatility and calendar risk filters
        ok_lv, why_lv = passes_liquidity_vol_filters(df1)
        blocked, why_block = is_blocked_by_calendars(symbol)
        if not ok_lv or blocked:
            logger.info(f"{symbol}: NO-TRADE stream — {why_lv or why_block}")
            return

        # Compute indicators + news
        dfI = compute_indicators(df1).dropna()
        tech = signal_from_indicators(dfI)

        news_df = fetch_company_news_finnhub(symbol)
        nscore = aggregate_news_bias(news_df)
        news_class = classify_news(nscore)

        fused = fuse_with_news(tech, news_class)
        px = float(dfI["close"].iloc[-1])

        logger.info(
            f"{symbol} 1m px={px:.2f} | tech={tech} | news={news_class} "
            f"| dir={fused['direction']} | conf={fused['confidence_score']} "
            f"| horizon={fused['suggested_horizon']} | {EDUCATION_ONLY}"
        )

    logger.info(f"Streaming {symbol}... press Ctrl+C to stop.")
    ibd.ib.run()  # starts the asyncio event loop for ib_insync

if __name__ == "__main__":
    stream_symbol("NVDA")
