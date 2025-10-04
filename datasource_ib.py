# datasource_ib.py
from __future__ import annotations
from typing import Tuple
import pandas as pd
from ib_insync import IB, Stock, util
from config import IB_HOST, IB_PORT, IB_CLIENT_ID, MIN_BARS

class IBData:
    """
    Thin wrapper around ib_insync for historical and real-time bars.
    Works with TWS or IB Gateway. Make sure IB_PORT matches your environment:
      - TWS paper: 7497, TWS live: 7496
      - IBG paper: 4002, IBG live: 4001
    """

    def __init__(self, host: str = IB_HOST, port: int = IB_PORT, client_id: int = IB_CLIENT_ID):
        self.host = host
        self.port = port
        self.client_id = client_id
        self.ib = IB()

    # --- lifecycle -----------------------------------------------------------
    def connect(self):
        if not self.ib.isConnected():
            self.ib.connect(self.host, self.port, clientId=self.client_id)

    def disconnect(self):
        if self.ib.isConnected():
            self.ib.disconnect()

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.disconnect()

    # --- data ---------------------------------------------------------------
    def fetch_historical(
        self,
        symbol: str,
        duration: str = "2 D",
        barSize: str = "5 mins",
        whatToShow: str = "TRADES",
        useRTH: bool = True,
    ) -> pd.DataFrame:
        """
        Pull historical bars (RTH by default). Returns a DataFrame indexed by datetime
        with columns: open, high, low, close, volume
        """
        self.connect()
        contract = Stock(symbol, "SMART", "USD", primaryExchange="NASDAQ")
        bars = self.ib.reqHistoricalData(
            contract,
            endDateTime="",
            durationStr=duration,
            barSizeSetting=barSize,
            whatToShow=whatToShow,
            useRTH=useRTH,
            formatDate=1,
            keepUpToDate=False,
        )
        df = util.df(bars)
        if df.empty:
            return pd.DataFrame()

        df.rename(
            columns={
                "date": "datetime",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
            },
            inplace=True,
        )
        df["datetime"] = pd.to_datetime(df["datetime"])
        df.set_index("datetime", inplace=True)
        return df[["open", "high", "low", "close", "volume"]].copy()

    def fetch_realtime_bars(self, symbol: str):
        """
        Subscribe to real-time 5-second bars (TRADES). You can aggregate these to 1-minute
        bars in your streaming loop.
        """
        self.connect()
        contract = Stock(symbol, "SMART", "USD", primaryExchange="NASDAQ")
        bars = self.ib.reqRealTimeBars(contract, whatToShow="TRADES", useRTH=True)
        return bars, contract