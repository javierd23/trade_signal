IB Signals — README

Education only — not financial advice.
This project produces directional signals (CALL/PUT ideas) for NASDAQ stocks using RSI + MACD + same-day news sentiment, with risk filters (liquidity/ATR, earnings, macro dates, session window). It does not place orders—you’ll review signals and buy options manually if you choose.

Prerequisites

IB Gateway or TWS running with API enabled

IB Gateway live: 4001, paper: 4002

TWS paper: 7497, live: 7496

.env configured (IB host/port, Finnhub API key, timezone)

Python venv and requirements installed

(If using VADER) download the lexicon once:

python -c "import nltk; nltk.download('vader_lexicon')"

Quick command cheat-sheet
# 0) Once per machine (VADER)
python -c "import nltk; nltk.download('vader_lexicon')"

# 1) Sanity-check news scorer
PYTHONPATH=. python scripts/sanity_news_check.py

# 2) Backtest a ticker (repeat for each watchlist symbol)
python backtest.py

# 3) Snapshot signals (writes to data/backtests/today_signals.csv)
python run_realtime.py

# 4) Stream one ticker live (minute bars)
python run_streaming.py

# 5) Optional dashboard (view today_signals.csv nicely)
streamlit run dashboard.py

# Shortlist & optionally open option chains in browser
PYTHONPATH=. python scripts/pick_candidates.py
PYTHONPATH=. python scripts/pick_candidates.py --since-minutes 30
PYTHONPATH=. python scripts/pick_candidates.py --symbols AAPL NVDA MSFT
PYTHONPATH=. python scripts/pick_candidates.py --open
PYTHONPATH=. python scripts/pick_candidates.py --open --provider ibkr
PYTHONPATH=. python scripts/pick_candidates.py --open --provider yahoo

Daily workflow (step-by-step)
1) Quick news sanity (optional, <15s)

Run

PYTHONPATH=. python scripts/sanity_news_check.py


Read it

Prints weighted_bias ∈ [-1, 1] and class: bullish | neutral | bearish.

Confirms your news model (VADER/FinBERT) and thresholds work.

2) Pick tickers that currently backtest OK (pre-market)

Run

python backtest.py


(Edit the symbol in backtest.py or run multiple times for AAPL, NVDA, MSFT, AMZN, META, etc.)

Read it

[AAPL] bars=XXX
Train: {...}
 Test: {'trades': N, 'hit_rate': X.XXXX, 'avg_under_ret': Y, 'opt_avg_pnl': Z}


What to look for (Test)

trades: aim for ≥ 10–20

hit_rate: > 0.52 is a decent start

opt_avg_pnl: should be > 0 (rough options proxy after costs)

Shortlist tickers with positive/meaningful test results.

3) Snapshot signals for your watchlist (after 09:40 ET; repeat intraday)

Run

python run_realtime.py


What it does

Pulls latest bars from IB, computes RSI/MACD + news, applies risk filters:

Liquidity/ATR thresholds

Earnings & macro window blocks (data/calendars/econ_events.csv)

Session window (09:40–11:30, 14:00–15:55 ET)

News gate (won’t long into bearish news or short into bullish news)

Appends per-symbol rows to data/backtests/today_signals.csv.

Read it (console example)

AAPL | px=227.12 | tech=bullish | news=neutral | dir=CALL (moderate) | conf=1 | horizon=intraday / 2–3 days


In the CSV

direction: CALL (high/moderate), PUT (high/moderate), or NEUTRAL / NO-TRADE

confidence: −2..+2 (tech + news)

horizon: intraday / 2–3 days or intraday to 1 week

(If enabled) reason: why it was neutral (filters, risk window, session, news gate)

Decision

Consider CALL/PUT rows with confidence ≥ 1.

Ignore NEUTRAL / NO-TRADE or rows with a blocking reason.

4) Live minute-by-minute monitoring (optional, per ticker)

Run

python run_streaming.py


Streams one symbol; run multiple shells for multiple tickers.

Logs when a new 1-min bar confirms a signal (same filters/gates).

Use to time entries (e.g., wait for the next minute close after a CALL/PUT appears).

5) Optional dashboard

Run

streamlit run dashboard.py


Shows today_signals.csv in a sortable table with filters (direction, symbols, etc.).

From signal → manual option (how to pick)

When you see a CALL/PUT signal (realtime/streaming):

Match expiry to horizon

intraday → same-day or nearest weekly (be careful with 0DTE risk)

2–3 days → nearest Friday weekly

intraday to 1 week → next Friday weekly

Pick a strike

Start ATM (≈ delta ~0.5)

For robustness (less theta), go slightly ITM (delta 0.55–0.65)

Liquidity check

Tight spread (ideally < ~5% of premium)

Decent volume & OI (e.g., OI > 500, day volume > 200)

Risk plan (education only)

Pre-define exit: e.g., stop at −30% to −40% of premium; target +30% to +60%; or exit on opposite signal

Keep size small; avoid trades near earnings/FOMC/CPI (scripts try to block these anyway)

What each gate is doing

Liquidity/ATR — filters low-movement markets (hard to beat option costs)

Calendar risk — avoids earnings & macro windows

Session window — skips the noisiest open & sleepy midday

News gate — CALLs blocked if news bearish, PUTs blocked if news bullish

Tech — your RSI + MACD logic provides the directional trigger

Shortlisting & opening option chains fast

Use the helper:

# show top ideas (default confidence >= 1)
PYTHONPATH=. python scripts/pick_candidates.py

# only signals from last 30 minutes
PYTHONPATH=. python scripts/pick_candidates.py --since-minutes 30

# limit to specific tickers
PYTHONPATH=. python scripts/pick_candidates.py --symbols AAPL NVDA MSFT

# open option chain tabs (IBKR → Yahoo → Nasdaq fallback)
PYTHONPATH=. python scripts/pick_candidates.py --open

# force provider
PYTHONPATH=. python scripts/pick_candidates.py --open --provider ibkr

Troubleshooting

ModuleNotFoundError: news
Run from project root or set PYTHONPATH=. when invoking scripts in scripts/.

IB connection refused
Verify the right port (IBG live=4001 / paper=4002; TWS paper=7497 / live=7496), API enabled, and firewall rules.

No signals show up
Check filters: liquidity/ATR, calendar risk, session window, news gate. Try different symbols and ensure data permissions.