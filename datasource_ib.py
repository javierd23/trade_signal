# datasource_ib.py
from __future__ import annotations
import pandas as pd
from ib_insync import IB, Stock, util
from config import IB_HOST, IB_PORT, IB_CLIENT_ID, MIN_BARS

class IBData:
    """
    Thin wrapper around ib_insync for historical and real-time bars.

    Port reminder:
      - TWS: paper=7497, live=7496
      - IB Gateway: paper=4002, live=4001  (default in config.py is 4001)
    """

    def __init__(self, host: str = IB_HOST, port: int = IB_PORT, client_id: int = IB_CLIENT_ID):
        self.host = host
        self.port = port
        self.client_id = client_id
        self.ib = IB()
        self._quiet_hooked = False

    # --- lifecycle -----------------------------------------------------------
    def connect(self):
        if not self.ib.isConnected():
            self.ib.connect(self.host, self.port, clientId=self.client_id)
            # Attach a tiny error filter to silence "321 Read-Only" spam,
            # but keep other errors visible.
            if not self._quiet_hooked:
                def _quiet_readonly_error(reqId, code, msg, misc):
                    if code == 321:
                        return  # API is Read-Only — harmless for our read-only usage
                    # Print other errors for visibility
                    print(f"IB ERR {code} [{reqId}]: {msg}")
                self.ib.errorEvent += _quiet_readonly_error
                self._quiet_hooked = True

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
        duration: str = "3 D",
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

        df.rename(columns={"date": "datetime"}, inplace=True)
        df["datetime"] = pd.to_datetime(df["datetime"])
        df.set_index("datetime", inplace=True)

        cols = ["open", "high", "low", "close", "volume"]
        for c in cols:
            if c not in df.columns:
                df[c] = None
        return df[cols].dropna()

    def fetch_realtime_bars(self, symbol: str):
        """
        Subscribe to real-time 5-second bars (TRADES). You can aggregate these to 1-minute
        bars in your streaming loop.
        """
        self.connect()
        contract = Stock(symbol, "SMART", "USD", primaryExchange="NASDAQ")
        bars = self.ib.reqRealTimeBars(contract, whatToShow="TRADES", useRTH=True)
        return bars, contract
