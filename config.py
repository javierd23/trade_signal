# config.py
import os
from dotenv import load_dotenv

load_dotenv()

# ===== IBKR connection (default for IB Gateway LIVE is 4001) =====
IB_HOST = os.getenv("IB_HOST", "127.0.0.1")
IB_PORT = int(os.getenv("IB_PORT", "4001"))   # IBG live=4001, IBG paper=4002, TWS paper=7497, TWS live=7496
IB_CLIENT_ID = int(os.getenv("IB_CLIENT_ID", "1001"))

# ===== External APIs =====
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")

# ===== Timezone (market logic assumes US RTH) =====
TIMEZONE = os.getenv("TIMEZONE", "America/New_York")

# ===== Indicator settings =====
RSI_WINDOW   = int(os.getenv("RSI_WINDOW", "14"))
MACD_FAST    = int(os.getenv("MACD_FAST", "12"))
MACD_SLOW    = int(os.getenv("MACD_SLOW", "26"))
MACD_SIGNAL  = int(os.getenv("MACD_SIGNAL", "9"))
ATR_WINDOW   = int(os.getenv("ATR_WINDOW", "14"))
VOL_LOOKBACK = int(os.getenv("VOL_LOOKBACK", "20"))

# ===== Technical thresholds =====
RSI_OVERSOLD  = float(os.getenv("RSI_OVERSOLD", "30"))
RSI_OVERBOUGHT = float(os.getenv("RSI_OVERBOUGHT", "70"))

# ===== News sentiment (VADER/FinBERT) =====
# classification thresholds on final aggregated sentiment in [-1, +1]
NEWS_BULLISH_MIN = float(os.getenv("NEWS_BULLISH_MIN", "0.10"))
NEWS_BEARISH_MAX = float(os.getenv("NEWS_BEARISH_MAX", "-0.10"))

# choose scorer: 0 = VADER (default), 1 = transformer (e.g., FinBERT)
USE_TRANSFORMER = bool(int(os.getenv("USE_TRANSFORMER", "0")))
TRANSFORMER_MODEL_NAME = os.getenv("TRANSFORMER_MODEL_NAME", "ProsusAI/finbert")

# recency weighting: newer news gets more weight (half-life in hours)
NEWS_HALFLIFE_HOURS = float(os.getenv("NEWS_HALFLIFE_HOURS", "8.0"))

# source reliability weights (edit to taste)
SOURCE_WEIGHTS = {
    "Bloomberg": 1.3,
    "Reuters": 1.25,
    "The Wall Street Journal": 1.2,
    "WSJ": 1.2,
    "Financial Times": 1.2,
    "CNBC": 1.1,
    "Yahoo Finance": 1.0,
    "MarketWatch": 1.0,
    "Seeking Alpha": 0.9,
    "Twitter": 0.6,
    "X": 0.6,
}

# ===== Risk filters =====
# avoid trading within +/- N days of these events
EARNINGS_AVOID_DAYS = int(os.getenv("EARNINGS_AVOID_DAYS", "1"))
MACRO_AVOID_DAYS    = int(os.getenv("MACRO_AVOID_DAYS", "1"))

# minimum market quality requirements
MIN_AVG_VOLUME = float(os.getenv("MIN_AVG_VOLUME", "1000000"))  # shares
MIN_ATR_PCT    = float(os.getenv("MIN_ATR_PCT", "0.5"))         # percent of price, e.g. 0.5 => 0.5%

# ===== Backtest / runtime data requirements =====
MIN_BARS = int(os.getenv("MIN_BARS", "120"))  # minimum bars required to compute indicators robustly

# backtest cost assumptions
TRANSACTION_COST_BPS = float(os.getenv("TRANSACTION_COST_BPS", "1.0"))  # underlying roundtrip bps
SLIPPAGE_BPS         = float(os.getenv("SLIPPAGE_BPS", "2.0"))          # additional bps
TRAIN_TEST_SPLIT     = float(os.getenv("TRAIN_TEST_SPLIT", "0.7"))      # chronological split ratio

# options proxy (very rough)
ATM_DELTA               = float(os.getenv("ATM_DELTA", "0.5"))
OPTION_SPREAD_BPS       = float(os.getenv("OPTION_SPREAD_BPS", "30.0"))
OPTION_NOTIONAL_PER_TRADE = float(os.getenv("OPTION_NOTIONAL_PER_TRADE", "10000"))

# ===== Output paths =====
SIGNALS_CSV = os.getenv("SIGNALS_CSV", "data/backtests/today_signals.csv")

# new convenience knobs (can be overridden via .env)
HIST_DURATION = os.getenv("HIST_DURATION", "3 D")
BAR_SIZE = os.getenv("BAR_SIZE", "5 mins")
ENFORCE_SESSION_WINDOW = os.getenv("ENFORCE_SESSION_WINDOW", "1") == "1"