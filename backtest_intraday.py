# backtest_intraday.py
from __future__ import annotations
import argparse
from dataclasses import dataclass
from datetime import datetime, time
import numpy as np
import pandas as pd
import pytz

from datasource_ib import IBData
from indicators import atr
from signals import compute_5min, compute_30min, decide_direction
from risk_filters import passes_intraday_quality
from utils.timeutils import in_session_window
from utils.logging_setup import setup_logger
from config import (
    TARGET_SYMBOL,
    HIST_DURATION_5, BAR_SIZE_5,
    HIST_DURATION_30, BAR_SIZE_30,
    ENFORCE_SESSION_WINDOW,
    UNDERLYING_COST_BPS, OPTION_SPREAD_BPS, ATM_DELTA,
    STOP_ATR_MULT, TARGET_ATR_MULT, MAX_HOLD_BARS,
    # for optional ATR override logic
    TIMEZONE, MIN_AVG_VOLUME, MIN_AVG_DOLLAR_VOL, MORNING_RELAX_FACTOR, MORNING_END, MIN_ATR_PCT,
)

logger = setup_logger("bt")
NY = pytz.timezone(TIMEZONE)

@dataclass
class Trade:
    side: int        # +1 long / -1 short
    entry_idx: int
    exit_idx: int | None
    entry_px: float
    stop_px: float
    tgt_px: float
    exit_px: float | None
    outcome: str | None  # "target" | "stop" | "time" | "flip"

def bps_to_frac(bps: float) -> float:
    return float(bps) / 10_000.0

def option_pnl_proxy(under_ret: float, side: int) -> float:
    """Very rough options proxy: delta*return minus spread (as fraction)."""
    spread_cost = bps_to_frac(OPTION_SPREAD_BPS)
    return ATM_DELTA * side * under_ret - spread_cost

def walk_forward(df5: pd.DataFrame, df30: pd.DataFrame) -> list[Trade]:
    """Evaluate rules incrementally on 5m bars; exits by stop/target/time/flip."""
    trades: list[Trade] = []
    d5 = compute_5min(df5).dropna()
    d30 = compute_30min(df30).dropna()

    if len(d5) < 120 or len(d30) < 220:
        logger.info("Not enough bars to backtest (need ~120 5m bars and ~220 30m bars).")
        return trades

    in_pos = False
    side = 0
    entry_idx = None
    entry_px = stop_px = tgt_px = None
    idx = d5.index

    for i in range(2, len(d5) - 1):  # leave one bar for exit marking
        ts = idx[i]
        if ENFORCE_SESSION_WINDOW and not in_session_window(ts):
            continue

        dirn, why = decide_direction(d5.iloc[: i + 1], d30.loc[: ts])
        this_side = 1 if dirn == "long" else -1 if dirn == "short" else 0

        if not in_pos:
            if this_side != 0:
                entry_idx = i
                entry_px = float(d5["close"].iloc[i])
                curr_atr = float(atr(d5.iloc[: i + 1], 14).iloc[-1])
                stop_dist = STOP_ATR_MULT * curr_atr
                tgt_dist = TARGET_ATR_MULT * curr_atr
                if this_side > 0:
                    stop_px = entry_px - stop_dist
                    tgt_px = entry_px + tgt_dist
                else:
                    stop_px = entry_px + stop_dist
                    tgt_px = entry_px - tgt_dist
                in_pos = True
                side = this_side
        else:
            high = float(d5["high"].iloc[i + 1])
            low = float(d5["low"].iloc[i + 1])
            close_next = float(d5["close"].iloc[i + 1])

            hit_stop = (low <= stop_px) if side > 0 else (high >= stop_px)
            hit_tgt = (high >= tgt_px) if side > 0 else (low <= tgt_px)

            exit_reason = None
            exit_px = None

            if hit_stop:
                exit_reason = "stop";   exit_px = stop_px
            elif hit_tgt:
                exit_reason = "target"; exit_px = tgt_px
            else:
                held = i - entry_idx
                if held >= MAX_HOLD_BARS:
                    exit_reason = "time"; exit_px = close_next
                else:
                    if this_side != 0 and this_side != side:
                        exit_reason = "flip"; exit_px = close_next

            if exit_reason:
                trades.append(Trade(
                    side=side, entry_idx=entry_idx, exit_idx=i + 1,
                    entry_px=entry_px, stop_px=stop_px, tgt_px=tgt_px,
                    exit_px=exit_px, outcome=exit_reason
                ))
                in_pos = False
                side = 0
                entry_idx = None

    return trades

def evaluate(trades: list[Trade]) -> dict:
    """Always returns all keys to avoid KeyError on empty runs."""
    base = {"trades": 0, "hit_rate": 0.0, "avg_under_ret": 0.0, "opt_avg_pnl": 0.0, "opt_sum_pnl": 0.0}
    if not trades:
        return base

    under_rets, opt_pnls, wins = [], [], 0
    cost = bps_to_frac(UNDERLYING_COST_BPS)

    for t in trades:
        if t.exit_px is None:
            continue
        raw_ret = (t.exit_px - t.entry_px) / t.entry_px
        signed_ret = t.side * raw_ret - cost
        under_rets.append(signed_ret)
        opt_pnls.append(option_pnl_proxy(raw_ret, t.side))
        if signed_ret > 0:
            wins += 1

    n = len(under_rets)
    if n == 0:
        return base

    return {
        "trades": n,
        "hit_rate": round(wins / n, 4),
        "avg_under_ret": round(float(np.mean(under_rets)), 6),
        "opt_avg_pnl": round(float(np.mean(opt_pnls)), 4),
        "opt_sum_pnl": round(float(np.sum(opt_pnls)), 4),
    }

def _passes_with_override(df5: pd.DataFrame, min_atr_pct: float) -> tuple[bool, str]:
    """Local copy of liquidity/ATR test with ATR% override."""
    if df5.empty or len(df5) < 20:
        return False, "Insufficient bars for filters"

    last_close = float(df5["close"].iloc[-1])
    curr_atr = float(atr(df5, 14).iloc[-1])
    atr_pct_val = (curr_atr / last_close * 100.0) if last_close > 0 else 0.0

    avg_shares = float(df5["volume"].tail(20).mean())
    avg_dollar = avg_shares * last_close

    # morning relax
    relax = 1.0
    try:
        hh, mm = map(int, MORNING_END.split(":"))
        if datetime.now(NY).time() < time(hh, mm):
            relax = MORNING_RELAX_FACTOR
    except Exception:
        pass

    min_sh = MIN_AVG_VOLUME * relax
    min_dv = MIN_AVG_DOLLAR_VOL * relax

    # prefer dollar-volume if configured
    if MIN_AVG_DOLLAR_VOL and MIN_AVG_DOLLAR_VOL > 0:
        if avg_dollar < min_dv:
            return False, f"Dollar volume ${avg_dollar:,.0f} < ${min_dv:,.0f}"
    else:
        if avg_shares < min_sh:
            return False, f"Avg volume {avg_shares:,.0f} < {min_sh:,.0f}"

    # use override threshold instead of config MIN_ATR_PCT
    if atr_pct_val < min_atr_pct * relax:
        return False, f"ATR% {atr_pct_val:.2f}% < {min_atr_pct * relax:.2f}%"
    return True, ""

def run_bt(sym: str, duration5: str, bar5: str, duration30: str, bar30: str, verbose: bool, min_atr_override: float | None):
    with IBData() as ibd:
        df5  = ibd.fetch_historical(sym, duration=duration5,  barSize=bar5)
        df30 = ibd.fetch_historical(sym, duration=duration30, barSize=bar30)

    if df5.empty or df30.empty:
        print(f"[{sym}] No data.")
        return

    # Filters: either use override or the shared function
    if min_atr_override is not None:
        ok, why = _passes_with_override(df5, min_atr_override)
        if not ok:
            logger.info(f"Series fails filters (override): {why}")
            metrics = {"trades": 0, "hit_rate": 0.0, "avg_under_ret": 0.0, "opt_avg_pnl": 0.0, "opt_sum_pnl": 0.0}
            print(f"[{sym}] 5m bars={len(df5)}  trades={metrics.get('trades',0)}  "
                  f"hit={metrics.get('hit_rate',0.0)}  avg_under={metrics.get('avg_under_ret',0.0)}  "
                  f"opt_avg={metrics.get('opt_avg_pnl',0.0)}  opt_sum={metrics.get('opt_sum_pnl',0.0)}")
            return
    else:
        ok, why = passes_intraday_quality(df5)
        if not ok:
            logger.info(f"Series fails filters: {why}")
            metrics = {"trades": 0, "hit_rate": 0.0, "avg_under_ret": 0.0, "opt_avg_pnl": 0.0, "opt_sum_pnl": 0.0}
            print(f"[{sym}] 5m bars={len(df5)}  trades={metrics.get('trades',0)}  "
                  f"hit={metrics.get('hit_rate',0.0)}  avg_under={metrics.get('avg_under_ret',0.0)}  "
                  f"opt_avg={metrics.get('opt_avg_pnl',0.0)}  opt_sum={metrics.get('opt_sum_pnl',0.0)}")
            return

    # Walk-forward trades & metrics
    trades = walk_forward(df5, df30)
    metrics = evaluate(trades)

    print(f"[{sym}] 5m bars={len(df5)}  trades={metrics.get('trades',0)}  "
          f"hit={metrics.get('hit_rate',0.0)}  avg_under={metrics.get('avg_under_ret',0.0)}  "
          f"opt_avg={metrics.get('opt_avg_pnl',0.0)}  opt_sum={metrics.get('opt_sum_pnl',0.0)}")

    if verbose and trades:
        for t in trades[:10]:
            ts_e = df5.index[t.entry_idx]
            ts_x = df5.index[t.exit_idx]
            dur  = (t.exit_idx - t.entry_idx) if t.exit_idx is not None else None
            raw  = (t.exit_px - t.entry_px) / t.entry_px * (1 if t.side > 0 else -1)
            print(f" {ts_e} -> {ts_x}  side={'LONG' if t.side>0 else 'SHORT'}  dur={dur}  "
                  f"entry={t.entry_px:.2f} exit={t.exit_px:.2f}  raw={raw:.4f}  outcome={t.outcome}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default=TARGET_SYMBOL)
    ap.add_argument("--duration5", default=HIST_DURATION_5)
    ap.add_argument("--bar5", default=BAR_SIZE_5)
    ap.add_argument("--duration30", default=HIST_DURATION_30)
    ap.add_argument("--bar30", default=BAR_SIZE_30)
    ap.add_argument("--min-atr-pct", type=float, default=None, help="Override ATR%% floor for this run (e.g., 0.25)")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    run_bt(args.symbol, args.duration5, args.bar5, args.duration30, args.bar30, args.verbose, args.min_atr_pct)
