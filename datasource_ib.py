# datasource_ib.py
from __future__ import annotations
import pandas as pd
from ib_insync import IB, Stock, Option, util

from config import IB_HOST, IB_PORT, IB_CLIENT_ID

class IBData:
    """
    ib_insync wrapper for historical bars and snapshots.
    """

    def __init__(self):
        self.ib = IB()
        self._quiet_hooked = False

    def connect(self):
        if not self.ib.isConnected():
            self.ib.connect(IB_HOST, IB_PORT, clientId=IB_CLIENT_ID)
            if not self._quiet_hooked:
                def _quiet_readonly_error(reqId, code, msg, misc):
                    if code == 321:  # Read-Only spam
                        return
                    print(f"IB ERR {code} [{reqId}]: {msg}")
                self.ib.errorEvent += _quiet_readonly_error
                self._quiet_hooked = True

    def disconnect(self):
        if self.ib.isConnected():
            self.ib.disconnect()

    def __enter__(self):
        self.connect();  return self

    def __exit__(self, *args):
        self.disconnect()

    # --------- Data ----------
    def fetch_historical(self, symbol: str, duration: str, barSize: str, useRTH: bool=True) -> pd.DataFrame:
        self.connect()
        contract = Stock(symbol, "SMART", "USD", primaryExchange="NASDAQ")
        bars = self.ib.reqHistoricalData(
            contract,
            endDateTime="",
            durationStr=duration,
            barSizeSetting=barSize,
            whatToShow="TRADES",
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
        cols = ["open","high","low","close","volume"]
        for c in cols:
            if c not in df.columns: df[c] = None
        return df[cols].dropna()

    def snapshot_stock(self, symbol: str):
        """Return last/close/marketPrice snapshot for stock."""
        self.connect()
        stk = Stock(symbol, "SMART", "USD", primaryExchange="NASDAQ")
        self.ib.qualifyContracts(stk)
        tk = self.ib.reqMktData(stk, "", snapshot=True, regulatorySnapshot=False)
        self.ib.sleep(1.0)
        return stk, tk

    def snapshot_option(self, contract: Option):
        """Return snapshot ticker for given qualified Option contract."""
        self.connect()
        self.ib.qualifyContracts(contract)
        tk = self.ib.reqMktData(contract, "", snapshot=True, regulatorySnapshot=False)
        self.ib.sleep(1.0)
        return tk

    def secdef_params(self, symbol: str):
        """Option chain params for symbol."""
        self.connect()
        return self.ib.reqSecDefOptParams(symbol, "", "STK", 0)
