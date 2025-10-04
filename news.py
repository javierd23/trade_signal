from __future__ import annotations
from datetime import datetime
import math
import os
import pandas as pd
import pytz
import requests

import nltk
from nltk.sentiment import SentimentIntensityAnalyzer

from config import (
    FINNHUB_API_KEY, TIMEZONE,
    NEWS_BULLISH_MIN, NEWS_BEARISH_MAX,
    NEWS_HALFLIFE_HOURS, SOURCE_WEIGHTS,
    USE_TRANSFORMER, TRANSFORMER_MODEL_NAME
)

# ---------- Setup ----------
# Make sure VADER is available
try:
    nltk.data.find("sentiment/vader_lexicon.zip")
except LookupError:
    try:
        nltk.download("vader_lexicon")
    except Exception:
        pass

NY = pytz.timezone(TIMEZONE)

# Lazy, optional transformer pipeline
_TRANSFORMER_PIPELINE = None
def _get_transformer_pipeline():
    """
    Returns a cached HuggingFace sentiment pipeline if USE_TRANSFORMER=1,
    else returns None. Will download the model the first time it runs.
    """
    global _TRANSFORMER_PIPELINE
    if not USE_TRANSFORMER:
        return None
    if _TRANSFORMER_PIPELINE is None:
        try:
            from transformers import pipeline
            _TRANSFORMER_PIPELINE = pipeline(
                "sentiment-analysis",
                model=TRANSFORMER_MODEL_NAME,
                top_k=None
            )
        except Exception:
            _TRANSFORMER_PIPELINE = None
    return _TRANSFORMER_PIPELINE

# ---------- Data fetch ----------
def fetch_company_news_finnhub(symbol: str) -> pd.DataFrame:
    """
    Pull today's company news for the ticker (Finnhub).
    Returns DataFrame with columns: datetime, headline, summary, source, url
    """
    if not FINNHUB_API_KEY:
        return pd.DataFrame()

    today = datetime.now(NY).date()
    url = "https://finnhub.io/api/v1/company-news"
    params = {"symbol": symbol, "from": str(today), "to": str(today), "token": FINNHUB_API_KEY}

    try:
        r = requests.get(url, params=params, timeout=15)
        if r.status_code != 200:
            return pd.DataFrame()
        items = r.json() or []
    except Exception:
        return pd.DataFrame()

    if not items:
        return pd.DataFrame()

    df = pd.DataFrame(items)
    keep = ["datetime", "headline", "summary", "source", "url"]
    for k in keep:
        if k not in df.columns:
            df[k] = None

    # Finnhub datetime is epoch seconds
    df["datetime"] = pd.to_datetime(df["datetime"], unit="s", errors="coerce") \
                        .dt.tz_localize("UTC").dt.tz_convert(NY)
    df["source"] = df["source"].fillna("Unknown")
    return df[keep].dropna(subset=["datetime"]).sort_values("datetime")

# ---------- Sentiment scoring ----------
_VADER = None
def _vader() -> SentimentIntensityAnalyzer:
    global _VADER
    if _VADER is None:
        _VADER = SentimentIntensityAnalyzer()
    return _VADER

def _score_vader(text: str) -> float:
    """VADER compound score in [-1, 1]."""
    if not text:
        return 0.0
    return float(_vader().polarity_scores(text)["compound"])

def _score_transformer(text: str) -> float:
    """
    Map transformer labels to [-1,1].
    FinBERT labels typically: 'positive'/'neutral'/'negative'.
    """
    if not text:
        return 0.0
    pipe = _get_transformer_pipeline()
    if pipe is None:
        return _score_vader(text)

    try:
        res = pipe(text, truncation=True)
        # Some pipelines return a list of dicts; we take highest score
        if isinstance(res, list):
            res = res[0]
        label = res.get("label", "").lower()
        score = float(res.get("score", 0.0))

        # Simple mapping; you can refine (e.g., use +score/-score magnitudes)
        if "pos" in label:
            return min(1.0, score)          # ~ +1
        if "neg" in label:
            return max(-1.0, -score)        # ~ -1
        return 0.0                           # neutral
    except Exception:
        # Fallback to VADER if transformer fails (e.g., no internet to pull model)
        return _score_vader(text)

def sentiment_score(text: str) -> float:
    """
    Unified scorer: transformer if enabled/available, else VADER.
    Returns [-1, 1].
    """
    if USE_TRANSFORMER:
        return _score_transformer(text)
    return _score_vader(text)

# ---------- Weights ----------
def recency_weight(ts: pd.Timestamp, now: pd.Timestamp) -> float:
    """
    Exponential decay by hours since publication.
    weight = 0.5 ** (hours / half_life)
    """
    if ts is None or pd.isna(ts):
        return 0.0
    if ts.tzinfo is None:
        ts = NY.localize(ts)
    hours = max((now - ts).total_seconds() / 3600.0, 0.0)
    half_life = max(float(NEWS_HALFLIFE_HOURS), 0.1)
    return 0.5 ** (hours / half_life)

def source_weight(source: str) -> float:
    return float(SOURCE_WEIGHTS.get(source, 1.0))

# ---------- Aggregation ----------
def aggregate_news_bias(df_news: pd.DataFrame) -> float:
    """
    Weighted average sentiment in [-1, 1] using:
      - sentiment_score(text)
      - recency_weight(datetime, now)
      - source_weight(source)
    """
    if df_news is None or df_news.empty:
        return 0.0

    now = datetime.now(NY)
    weighted = []
    for _, r in df_news.iterrows():
        text = f"{r.get('headline','')} {r.get('summary','')}".strip()
        s = sentiment_score(text)
        w = recency_weight(r.get("datetime"), now) * source_weight(r.get("source","Unknown"))
        if w > 0:
            weighted.append((s, w))

    if not weighted:
        return 0.0

    num = sum(s * w for s, w in weighted)
    den = sum(w for _, w in weighted) or 1.0
    return float(num / den)

def classify_news(sent_score: float) -> str:
    if sent_score >= NEWS_BULLISH_MIN:
        return "bullish"
    if sent_score <= NEWS_BEARISH_MAX:
        return "bearish"
    return "neutral"