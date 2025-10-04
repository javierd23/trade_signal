# backtest.py
from __future__ import annotations
import numpy as np
import pandas as pd
from datasource_ib import IBData
from signals import compute_indicators, signal_from_indicators
from config import (
    MIN_BARS,
    TRANSACTION_COST_BPS, SLIPPAGE_BPS, TRAIN_TEST_SPLIT,
    ATM_DELTA, OPTION_SPREAD_BPS, OPTION_NOTIONAL_PER_TRADE,
)
from utils.timeutils import now_ny
from news import fetch_company_news_finnhub, aggregate_news_bias, classify_news

EDUCATION_ONLY = "Education only — not financial advice."
HOLD_BARS = 5  # try 3..8 depending on bar size

def bps_to_frac(bps: float) -> float:
    return float(bps) / 10_000.0

def option_proxy_pnl(dir_sign: int, under_ret: float) -> float:
    """
    Very rough options PnL proxy using delta only.
    PnL ≈ delta * (direction * underlying_return) * notional - option_spread_cost
    """
    spread_cost = OPTION_NOTIONAL_PER_TRADE * bps_to_frac(OPTION_SPREAD_BPS)
    return ATM_DELTA * (dir_sign * under_ret) * OPTION_NOTIONAL_PER_TRADE - spread_cost

def run_backtest(symbol: str = "AAPL", duration: str = "8 W", barSize: str = "30 mins") -> None:
    with IBData() as ibd:
        df = ibd.fetch_historical(symbol, duration=duration, barSize=barSize)
    if df.empty or len(df) < MIN_BARS:
        print(f"[{symbol}] Not enough data. {EDUCATION_ONLY}")
        return

    dfI = compute_indicators(df).dropna()
    if dfI.empty or len(dfI) < MIN_BARS:
        print(f"[{symbol}] No indicator rows after dropna. {EDUCATION_ONLY}")
        return

    closes = dfI["close"].values
    idx = dfI.index

    # Pre-fetch "today" news once (we only have reliable same-day news API in this setup)
    today_ny = now_ny().date()
    today_news_df = fetch_company_news_finnhub(symbol)
    today_news_cls = classify_news(aggregate_news_bias(today_news_df)) if not today_news_df.empty else "neutral"

    signals: list[str] = []
    under_returns: list[float] = []

    # Build step-ahead multi-bar returns and apply same news gate when bar is from "today"
    for i in range(1, len(dfI) - 1 - HOLD_BARS):
        entry_ts = idx[i]
        entry_day = entry_ts.date()  # naive index from IB; day compare is fine

        bias = signal_from_indicators(dfI.iloc[: i + 1])

        # NEWS GATE (today only): don't long if news is bearish; don't short if news is bullish
        if entry_day == today_ny:
            if (bias == "bullish" and today_news_cls == "bearish") or (bias == "bearish" and today_news_cls == "bullish"):
                bias = "neutral"

        # multi-bar forward return
        future_px = dfI["close"].iloc[i + HOLD_BARS]
        curr_px   = dfI["close"].iloc[i]
        under_returns.append((future_px - curr_px) / curr_px)
        signals.append(bias)

    y = np.array([1 if s == "bullish" else -1 if s == "bearish" else 0 for s in signals])
    r = np.array(under_returns)

    split = int(len(y) * TRAIN_TEST_SPLIT)

    def evaluate_slice(y_: np.ndarray, r_: np.ndarray) -> dict:
        mask = y_ != 0
        if mask.sum() == 0:
            return {"trades": 0, "hit_rate": 0.0, "avg_under_ret": 0.0, "opt_avg_pnl": 0.0}

        # costs on underlying for directional bets
        cost = bps_to_frac(TRANSACTION_COST_BPS + SLIPPAGE_BPS)
        signed_under = np.sign(y_[mask]) * r_[mask] - cost
        hit_rate = float((signed_under > 0).mean())
        avg_under = float(signed_under.mean())

        # options delta proxy
        opt = [option_proxy_pnl(int(np.sign(y_[mask][i])), float(r_[mask][i])) for i in range(mask.sum())]
        opt_avg = float(np.mean(opt)) if opt else 0.0

        return {
            "trades": int(mask.sum()),
            "hit_rate": round(hit_rate, 4),
            "avg_under_ret": round(avg_under, 6),
            "opt_avg_pnl": round(opt_avg, 2),
        }

    train = evaluate_slice(y[:split], r[:split])
    test  = evaluate_slice(y[split:], r[split:])

    print(f"[{symbol}] bars={len(dfI)}   {EDUCATION_ONLY}")
    print("Train:", train)
    print(" Test:", test)

if __name__ == "__main__":
    run_backtest()
