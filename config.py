# config.py
import os
from dotenv import load_dotenv
load_dotenv()

# ====== Core ======
TARGET_SYMBOL = os.getenv("TARGET_SYMBOL", "NVDA")     # <— change your single ticker here
TIMEZONE = os.getenv("TIMEZONE", "America/New_York")

# IBKR connection (default: IB Gateway LIVE=4001)
IB_HOST = os.getenv("IB_HOST", "127.0.0.1")
IB_PORT = int(os.getenv("IB_PORT", "4001"))
IB_CLIENT_ID = int(os.getenv("IB_CLIENT_ID", "1001"))

# ====== Data windows ======
# 5-min bars for entries; 30-min bars for regime
HIST_DURATION_5 = os.getenv("HIST_DURATION_5", "5 D")
HIST_DURATION_30 = os.getenv("HIST_DURATION_30", "30 D")
BAR_SIZE_5 = os.getenv("BAR_SIZE_5", "5 mins")
BAR_SIZE_30 = os.getenv("BAR_SIZE_30", "30 mins")

# ====== Session window ======
ENFORCE_SESSION_WINDOW = os.getenv("ENFORCE_SESSION_WINDOW", "1") == "1"
SESSION_AM_START = os.getenv("SESSION_AM_START", "09:40")  # skip opening minute noise
SESSION_AM_END   = os.getenv("SESSION_AM_END",   "11:30")
SESSION_PM_START = os.getenv("SESSION_PM_START", "14:00")
SESSION_PM_END   = os.getenv("SESSION_PM_END",   "15:55")

# ====== Indicator settings ======
RSI_LEN = int(os.getenv("RSI_LEN", "7"))
EMA_FAST_5 = int(os.getenv("EMA_FAST_5", "8"))
EMA_SLOW_5 = int(os.getenv("EMA_SLOW_5", "21"))
EMA_FAST_30 = int(os.getenv("EMA_FAST_30", "50"))
EMA_SLOW_30 = int(os.getenv("EMA_SLOW_30", "200"))
MACD_FAST = int(os.getenv("MACD_FAST", "12"))
MACD_SLOW = int(os.getenv("MACD_SLOW", "26"))
MACD_SIGNAL = int(os.getenv("MACD_SIGNAL", "9"))
MACD_HIST_SIGMA = float(os.getenv("MACD_HIST_SIGMA", "0.5"))  # hist must exceed k * std

# ====== Filters (intraday quality) ======
MIN_ATR_PCT = float(os.getenv("MIN_ATR_PCT", "0.5"))     # e.g., 0.5% floor
MIN_AVG_VOLUME = float(os.getenv("MIN_AVG_VOLUME", "0")) # if >0 use shares/bar
MIN_AVG_DOLLAR_VOL = float(os.getenv("MIN_AVG_DOLLAR_VOL", "20000000"))  # $ per 5m bar
VOL_MULTIPLIER_LAST_BAR = float(os.getenv("VOL_MULTIPLIER_LAST_BAR", "1.2"))  # last bar ≥ 1.2x avg(20)
MORNING_RELAX_FACTOR = float(os.getenv("MORNING_RELAX_FACTOR", "0.7"))
MORNING_END = os.getenv("MORNING_END", "10:15")

# ====== Earnings avoidance ======
EARNINGS_AVOID_DAYS = int(os.getenv("EARNINGS_AVOID_DAYS", "1"))
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")  # optional, used only for earnings date

# ====== Trading toggles ======
ENABLE_TRADING = os.getenv("ENABLE_TRADING", "0") == "1"  # 0=dry-run, 1=transmit (PAPER FIRST)
ACCOUNT = os.getenv("ACCOUNT", "")                        # e.g., U1234567 (paper)
ORDER_TIF = os.getenv("ORDER_TIF", "DAY")
RISK_PER_TRADE_USD = float(os.getenv("RISK_PER_TRADE_USD", "200"))

# Bracket on option premium
STOP_PCT = float(os.getenv("STOP_PCT", "0.30"))    # 30% loss stop
TARGET_PCT = float(os.getenv("TARGET_PCT", "0.50"))# 50% gain take profit

# ====== Option selection ======
DELTA_MIN = float(os.getenv("DELTA_MIN", "0.45"))
DELTA_MAX = float(os.getenv("DELTA_MAX", "0.65"))
MAX_ABS_THETA = float(os.getenv("MAX_ABS_THETA", "0.10"))      # per-day theta (rough, abs)
MIN_OPTION_VOLUME = int(os.getenv("MIN_OPTION_VOLUME", "200"))  # today’s volume
MAX_SPREAD_PCT = float(os.getenv("MAX_SPREAD_PCT", "0.05"))     # 5% of mid
MAX_IV = float(os.getenv("MAX_IV", "3.0"))                      # cap absurd IV (absolute, e.g., 3 = 300%)

# ====== Output ======
LOG_DIR = os.getenv("LOG_DIR", "logs")

# ==== Backtest knobs ====
UNDERLYING_COST_BPS = float(os.getenv("UNDERLYING_COST_BPS", "1.0"))   # round-trip bps on underlying
OPTION_SPREAD_BPS   = float(os.getenv("OPTION_SPREAD_BPS", "30.0"))    # option spread as bps of notional proxy
ATM_DELTA           = float(os.getenv("ATM_DELTA", "0.5"))             # delta proxy for options
STOP_ATR_MULT       = float(os.getenv("STOP_ATR_MULT", "0.8"))         # initial stop = 0.8 x ATR
TARGET_ATR_MULT     = float(os.getenv("TARGET_ATR_MULT", "1.0"))       # target = 1.0 x ATR
MAX_HOLD_BARS       = int(os.getenv("MAX_HOLD_BARS", "24"))            # max bars to hold (5m bars: 24 ≈ 2h)
