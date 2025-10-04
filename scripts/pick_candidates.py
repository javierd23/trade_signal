# scripts/pick_candidates.py
from __future__ import annotations
import argparse, sys, webbrowser
from pathlib import Path
import pandas as pd

DEFAULT_CSV = "data/backtests/today_signals.csv"

def build_links(symbol: str, provider: str = "auto") -> list[str]:
    """
    Return a list of candidate URLs to open for the ticker's option chain.
    'auto' tries IBKR first, then Yahoo, then Nasdaq.
    """
    s = symbol.upper()
    ibkr_candidates = [
        # These routes may vary; first one usually redirects to login and then options view.
        f"https://clientportal.interactivebrokers.com/portal/#/symbol/{s}/options",
        f"https://clientportal.interactivebrokers.com/portal/#/symbol/{s}",
    ]
    yahoo = [f"https://finance.yahoo.com/quote/{s}/options"]
    nasdaq = [f"https://www.nasdaq.com/market-activity/stocks/{s}/option-chain"]

    if provider == "ibkr":
        return ibkr_candidates
    if provider == "yahoo":
        return yahoo
    if provider == "nasdaq":
        return nasdaq
    # auto
    return ibkr_candidates + yahoo + nasdaq

def load_signals(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists():
        print(f"ERROR: CSV not found: {csv_path}")
        sys.exit(1)
    df = pd.read_csv(csv_path)
    # Normalize expected columns
    for col in ["direction","confidence","symbol","ts"]:
        if col not in df.columns:
            print(f"ERROR: Missing column '{col}' in {csv_path}")
            sys.exit(1)
    # Best-effort parsing
    df["confidence"] = pd.to_numeric(df["confidence"], errors="coerce").fillna(0).astype(int)
    df["ts"] = pd.to_datetime(df["ts"], errors="coerce")
    return df

def filter_candidates(
    df: pd.DataFrame,
    min_conf: int = 1,
    symbols: list[str] | None = None,
    since_minutes: int | None = None,
) -> pd.DataFrame:
    out = df.copy()

    # Remove NEUTRAL/NO-TRADE
    out = out[~out["direction"].str.startswith("NEUTRAL", na=False)]
    out = out[~out["direction"].str.startswith("NO-TRADE", na=False)]

    # Confidence
    out = out[out["confidence"] >= min_conf]

    # Symbol filter (if provided)
    if symbols:
        symbols = [s.upper() for s in symbols]
        out = out[out["symbol"].str.upper().isin(symbols)]

    # Recency filter
    if since_minutes is not None and "ts" in out.columns and not out["ts"].isna().all():
        cutoff = pd.Timestamp.utcnow() - pd.Timedelta(minutes=since_minutes)
        # Handle tz-naive timestamps by converting to UTC-naive for compare
        out = out[out["ts"].astype("datetime64[ns]").dt.tz_localize(None) >= cutoff.to_pydatetime()]

    # Sort: newest first, then highest confidence
    out = out.sort_values(["confidence","ts"], ascending=[False, False])

    # Keep relevant columns if present
    keep = [c for c in ["ts","symbol","price","tech_bias","news_bias","direction","confidence","horizon","reason"] if c in out.columns]
    return out[keep]

def print_table(df: pd.DataFrame, max_rows: int = 8):
    if df.empty:
        print("No candidates matched your filters.")
        return
    to_show = df.head(max_rows).copy()
    # Pretty print
    from textwrap import shorten
    def fmt_row(r):
        ts = r.get("ts","")
        sym = r.get("symbol","")
        px = r.get("price","")
        dirn = r.get("direction","")
        conf = r.get("confidence","")
        hor = r.get("horizon","")
        tech = r.get("tech_bias","")
        news = r.get("news_bias","")
        reason = r.get("reason","")
        reason = shorten(str(reason), width=60) if pd.notna(reason) and reason != "" else ""
        return f"{ts}  {sym:<6} px={px:<8} dir={dirn:<18} conf={conf:<2}  tech={tech:<7} news={news:<7}  {hor:<20} {reason}"

    print("\n=== Top candidates ===")
    for _, r in to_show.iterrows():
        print(fmt_row(r))
    print()

def open_links(df: pd.DataFrame, provider: str, max_open: int = 4):
    opened = 0
    for _, r in df.head(max_open).iterrows():
        symbol = str(r["symbol"]).upper()
        urls = build_links(symbol, provider)
        ok = False
        for url in urls:
            try:
                webbrowser.open_new_tab(url)
                ok = True
                break
            except Exception:
                continue
        print(f"Opened {symbol} in browser ({provider if provider!='auto' else 'auto'})" + ("" if ok else " — failed"))
        opened += 1
    if opened == 0:
        print("Nothing opened (no candidates or browser blocked).")

def main():
    p = argparse.ArgumentParser(description="Pick strongest CALL/PUT candidates from today_signals.csv")
    p.add_argument("--csv", default=DEFAULT_CSV, help="Path to signals CSV (default: data/backtests/today_signals.csv)")
    p.add_argument("--min-confidence", type=int, default=1, help="Minimum confidence score to include (default: 1)")
    p.add_argument("--symbols", nargs="*", help="Limit to these tickers (space-separated)")
    p.add_argument("--since-minutes", type=int, help="Only include signals newer than N minutes")
    p.add_argument("--max-show", type=int, default=8, help="Max rows to print (default: 8)")
    p.add_argument("--open", action="store_true", help="Open option-chain pages in your default browser")
    p.add_argument("--provider", choices=["auto","ibkr","yahoo","nasdaq"], default="auto", help="Where to open option chains (default: auto)")
    p.add_argument("--max-open", type=int, default=4, help="Max tabs to open if --open (default: 4)")
    args = p.parse_args()

    df = load_signals(Path(args.csv))
    dfc = filter_candidates(
        df,
        min_conf=args.min_confidence,
        symbols=args.symbols,
        since_minutes=args.since_minutes,
    )
    print_table(dfc, max_rows=args.max_show)

    if args.open and not dfc.empty:
        open_links(dfc, provider=args.provider, max_open=args.max_open)

if __name__ == "__main__":
    main()