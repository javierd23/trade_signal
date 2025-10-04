1) Quick news sanity (optional, <15s)

Run

PYTHONPATH=. python scripts/sanity_news_check.py


Read it

Prints weighted_bias ∈ [-1, 1] and class: bullish | neutral | bearish.

Confirms your news model (VADER/FinBERT) and thresholds are working.

2) Pick tickers that currently backtest OK (pre-market)

Run

python backtest.py


(You can edit symbol inside backtest.py or run multiple times for AAPL, NVDA, MSFT, AMZN, META.)

Read it

You’ll see:

[AAPL] bars=XXX
Train: {...}
 Test: {'trades': N, 'hit_rate': X.XXXX, 'avg_under_ret': Y, 'opt_avg_pnl': Z}


What to look for on the Test slice:

trades: at least ~10–20 (for minimal statistical meaning)

hit_rate: higher is better; >0.52 is a decent start

opt_avg_pnl: should be > 0 (our rough options proxy after costs)

Use this to shortlist tickers for today. Skip those with weak/negative results.

3) Snapshot signals for your watchlist (after 9:40 ET; repeatable intraday)

Run

python run_realtime.py


What it does

Pulls the latest bars from IB, computes RSI/MACD + news, applies risk filters:

liquidity/ATR thresholds

earnings & macro window blocks (econ_events.csv)

session window (09:40–11:30, 14:00–15:55 ET)

news gate (won’t long into bearish news or short into bullish news)

Appends a row per symbol to data/backtests/today_signals.csv.

Read it

Console line per ticker like:

AAPL | px=227.12 | tech=bullish | news=neutral | dir=CALL (moderate) | conf=1 | horizon=intraday / 2–3 days


In the CSV you’ll see columns:

direction: CALL (high/moderate), PUT (high/moderate), or NEUTRAL / NO-TRADE

confidence: −2..+2 (sum of tech + news)

horizon: intraday / 2–3 days or intraday to 1 week

(If you added the earlier patch) reason: why it was neutral (filters, risk window, session window, news gate)

Decision

Consider only CALL/PUT rows with confidence ≥ 1.

Ignore NEUTRAL/NO-TRADE or anything with a blocking reason.

4) Live minute-by-minute monitoring (optional, per ticker)

Run

python run_streaming.py


(Streams one symbol; you can run multiple shells for multiple tickers.)

Read it

Logs every time a new 1-min bar confirms a signal (same filters & gates).

Use this to time entries (e.g., wait for the next minute close after a CALL/PUT appears).

5) Optional dashboard view

Run

streamlit run dashboard.py


Shows the today_signals.csv in a table with filters. Quick way to sort by direction/confidence.

How to go from signal → manual option

When you see a CALL/PUT in realtime/streaming:

Match expiry to horizon

intraday → same-day or nearest weekly (be mindful of zero-DTE risk).

2–3 days → nearest Friday weekly.

intraday to 1 week → next Friday weekly.

Pick a strike

Start ATM (≈ delta ~0.5).

If you want more robustness (less theta), go slightly ITM (delta 0.55–0.65).

Liquidity check

Tight spread (ideally < 5% of premium).

Decent volume & OI (e.g., OI > 500, volume > 200 on the day).

Risk management (education only)

Pre-define exit: e.g., stop at −30% to −40% of premium, target +30% to +60%, or exit on opposite signal.

Keep size small; avoid trades if near earnings/FOMC/CPI (the scripts will already try to block those).

Quick command cheat-sheet
# 0) Once per machine (VADER)
python -c "import nltk; nltk.download('vader_lexicon')"

# 1) Sanity-check news scorer
PYTHONPATH=. python scripts/sanity_news_check.py

# 2) Backtest a ticker (repeat for each watchlist name)
python backtest.py

# 3) Snapshot signals (writes to data/backtests/today_signals.csv)
python run_realtime.py

# 4) Stream one ticker live (minute bars)
python run_streaming.py

# 5) Optional dashboard
streamlit run dashboard.py

What each gate is doing (so your expectations match)

Liquidity/ATR: filters out dead/low-move conditions (hard to beat option costs).

Calendar risk: avoids earnings & macro windows.

Session window: skips the noisiest open & the sleepy midday zone.

News gate: CALLs aren’t allowed when news is bearish, PUTs aren’t allowed when bullish.

Tech: your RSI+MACD logic provides the directional trigger.


# show top ideas from today's signals (default confidence >= 1)
PYTHONPATH=. python scripts/pick_candidates.py

# only consider signals from the last 30 minutes
PYTHONPATH=. python scripts/pick_candidates.py --since-minutes 30

# limit to a few tickers
PYTHONPATH=. python scripts/pick_candidates.py --symbols AAPL NVDA MSFT

# open option chain pages (tries IBKR, then Yahoo, then Nasdaq)
PYTHONPATH=. python scripts/pick_candidates.py --open

# force a specific provider
PYTHONPATH=. python scripts/pick_candidates.py --open --provider ibkr
PYTHONPATH=. python scripts/pick_candidates.py --open --provider yahoo