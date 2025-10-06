# run_trade.py
from __future__ import annotations
from datasource_ib import IBData
from signals import compute_5min, compute_30min, decide_direction
from risk_filters import passes_intraday_quality, is_blocked_by_earnings
from utils.timeutils import now_ny, in_session_window
from utils.logging_setup import setup_logger
from trading import choose_option, place_bracket
from config import (
    TARGET_SYMBOL, HIST_DURATION_5, HIST_DURATION_30, BAR_SIZE_5, BAR_SIZE_30,
    ENFORCE_SESSION_WINDOW
)

logger = setup_logger()

def main():
    sym = TARGET_SYMBOL
    with IBData() as ibd:
        # Session window gate
        if ENFORCE_SESSION_WINDOW and not in_session_window(now_ny()):
            logger.info(f"{sym}: NO-TRADE (session window)")
            return

        # Earnings block
        blocked, why = is_blocked_by_earnings(sym)
        if blocked:
            logger.info(f"{sym}: NO-TRADE (earnings) — {why}")
            return

        # Pull history
        df5 = ibd.fetch_historical(sym, duration=HIST_DURATION_5, barSize=BAR_SIZE_5)
        df30 = ibd.fetch_historical(sym, duration=HIST_DURATION_30, barSize=BAR_SIZE_30)
        if df5.empty or df30.empty:
            logger.info(f"{sym}: NO-TRADE (no data)")
            return

        # Filters
        ok, why = passes_intraday_quality(df5)
        if not ok:
            logger.info(f"{sym}: NO-TRADE (filters) — {why}")
            return

        # Indicators & decision
        d5 = compute_5min(df5)
        d30 = compute_30min(df30)
        direction, reason = decide_direction(d5, d30)
        if direction == "neutral":
            logger.info(f"{sym}: NO-TRADE (neutral) — {reason}")
            return

        logger.info(f"{sym}: SIGNAL = {direction.upper()} — {reason}")

        # Choose option & place bracket
        picked = choose_option(ibd.ib, sym, "long" if direction=="long" else "short")
        if not picked:
            logger.info(f"{sym}: NO-TRADE (no suitable option found)")
            return

        logger.info(f"{sym}: Chosen {picked.contract.localSymbol} "
                    f"mid≈{picked.meta['mid']:.2f} bid/ask={picked.meta['bid']:.2f}/{picked.meta['ask']:.2f} "
                    f"Δ={picked.meta['delta']:.2f} θ={picked.meta['theta']:.3f} IV={picked.meta['iv']:.2f} "
                    f"vol={picked.meta['vol']} spread%={picked.meta['spread_pct']*100:.1f}% "
                    f"qty={picked.qty} entry={picked.entry_limit:.2f} stop={picked.stop_price:.2f} target={picked.target_price:.2f}")

        place_bracket(ibd.ib, picked)
        logger.info(f"{sym}: Submitted (or dry-run printed) bracket")

if __name__ == "__main__":
    main()
