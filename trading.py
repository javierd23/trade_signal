# trading.py
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta
import math
import pytz

from ib_insync import IB, Stock, Option, LimitOrder, StopOrder
from config import (
    TIMEZONE, ENABLE_TRADING, ACCOUNT, ORDER_TIF, RISK_PER_TRADE_USD,
    STOP_PCT, TARGET_PCT, DELTA_MIN, DELTA_MAX, MAX_ABS_THETA,
    MIN_OPTION_VOLUME, MAX_SPREAD_PCT, MAX_IV
)

NY = pytz.timezone(TIMEZONE)

@dataclass
class PickedOption:
    contract: Option
    entry_limit: float
    stop_price: float
    target_price: float
    qty: int
    meta: dict

def next_friday(now: datetime) -> str:
    d = now
    # Friday is weekday=4
    days_ahead = (4 - d.weekday()) % 7
    if days_ahead == 0 and d.time() > NY.localize(datetime(d.year, d.month, d.day, 15, 45)).timetz():
        days_ahead = 7
    expiry = (d + timedelta(days=days_ahead)).strftime("%Y%m%d")
    return expiry

def choose_option(ib: IB, symbol: str, direction: str) -> PickedOption | None:
    """
    Choose a near-ATM weekly option with constraints on delta/theta/IV/volume/spread%.
    """
    stk = Stock(symbol, 'SMART', 'USD', primaryExchange='NASDAQ')
    ib.qualifyContracts(stk)
    tks = ib.reqMktData(stk, "", snapshot=True); ib.sleep(1.0)
    last = tks.last or tks.close or tks.marketPrice()
    if not last or last <= 0: return None

    right = 'C' if direction == "long" else 'P'
    expiry = next_friday(datetime.now(NY))
    # Round strike to nearest whole
    strike = round(last)

    def mkopt(k: float) -> Option:
        return Option(symbol, expiry, k, right, 'SMART')

    # try a small band around ATM
    strikes = [strike-2, strike-1, strike, strike+1, strike+2]
    best = None

    for k in strikes:
        opt = mkopt(k)
        ib.qualifyContracts(opt)
        tk = ib.reqMktData(opt, "", snapshot=True, regulatorySnapshot=False)
        ib.sleep(0.7)

        bid = tk.bid if tk.bid and tk.bid > 0 else None
        ask = tk.ask if tk.ask and tk.ask > 0 else None
        if not bid or not ask: continue

        mid = (bid + ask) / 2.0
        spread_pct = (ask - bid) / mid if mid else 1.0
        if spread_pct > MAX_SPREAD_PCT: continue

        vol = tk.volume or 0
        if vol < MIN_OPTION_VOLUME: continue

        g = getattr(tk, "modelGreeks", None)
        if g is None: continue
        delta = abs(getattr(g, "delta", 0.0) or 0.0)
        theta = abs(getattr(g, "theta", 0.0) or 0.0)
        iv = getattr(g, "impliedVol", None) or getattr(tk, "impliedVolatility", None) or 0.0

        if not (DELTA_MIN <= delta <= DELTA_MAX): continue
        if theta > MAX_ABS_THETA: continue
        if iv <= 0 or iv > MAX_IV: continue

        # prefer tighter spreads and higher volume
        score = spread_pct - (vol/100000.0)  # lower is better
        meta = {"strike": k, "bid": bid, "ask": ask, "mid": mid, "delta": delta, "theta": theta, "iv": iv, "vol": vol, "spread_pct": spread_pct}
        if (best is None) or (score < best[0]):
            best = (score, opt, mid, meta)

    if best is None: return None

    _, opt, mid, meta = best
    entry = round(meta["ask"] if meta["ask"] else mid*1.02, 2)
    stop = round(max(0.01, entry * (1.0 - STOP_PCT)), 2)
    target = round(entry * (1.0 + TARGET_PCT), 2)

    # risk-based qty (rough): RISK / (entry * STOP_PCT)
    qty = max(1, int(math.floor(RISK_PER_TRADE_USD / max(0.01, entry * STOP_PCT))))

    return PickedOption(contract=opt, entry_limit=entry, stop_price=stop, target_price=target, qty=qty, meta=meta)

def place_bracket(ib: IB, picked: PickedOption):
    parent = LimitOrder('BUY', picked.qty, picked.entry_limit, tif=ORDER_TIF, account=(ACCOUNT or None))
    parent.transmit = False
    tp = LimitOrder('SELL', picked.qty, picked.target_price, tif=ORDER_TIF, account=(ACCOUNT or None))
    tp.transmit = False
    sl = StopOrder('SELL', picked.qty, picked.stop_price, tif=ORDER_TIF, account=(ACCOUNT or None))
    sl.transmit = True  # last leg transmits all

    # OCA group so one exit cancels the other
    oca = f"OCA_{picked.contract.symbol}_{int(datetime.now().timestamp())}"
    tp.ocaGroup = sl.ocaGroup = oca
    tp.ocaType = sl.ocaType = 1

    ib.qualifyContracts(picked.contract)
    parent.orderId = ib.client.getReqId()
    tp.parentId = parent.orderId
    sl.parentId = parent.orderId

    if ENABLE_TRADING:
        ib.placeOrder(picked.contract, parent)
        ib.placeOrder(picked.contract, tp)
        ib.placeOrder(picked.contract, sl)
    else:
        print("[DRY RUN] Would place bracket:")
        print("  BUY  LMT", picked.qty, "@", picked.entry_limit, picked.contract)
        print("  SELL LMT", picked.qty, "@", picked.target_price, "(TP)")
        print("  SELL STP", picked.qty, "@", picked.stop_price,   "(SL)")
