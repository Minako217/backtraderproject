from pathlib import Path

import backtrader as bt
import pandas as pd


DATA_DIR = Path(__file__).parent.parent / "data" / "raw"


class PandasFundamentalData(bt.feeds.PandasData):
    """扩展 PandasData，附加基本面与行情衍生列。"""

    lines = ("market_cap", "pe", "pb", "roe", "turnover")
    params = (
        ("market_cap", -1),
        ("pe", -1),
        ("pb", -1),
        ("roe", -1),
        ("turnover", -1),
    )


def load_universe(path: str | Path) -> list[str]:
    """加载股票池代码列表（CSV 须包含 symbol 列）。"""
    df = pd.read_csv(path, dtype={"symbol": str})
    return df["symbol"].tolist()


def load_feed(symbol: str, start_date: str, end_date: str,
              data_dir: Path = DATA_DIR) -> PandasFundamentalData | None:
    """读取 data/raw/{symbol}.csv 并构造 backtrader DataFeed。"""
    csv_path = data_dir / f"{symbol}.csv"
    if not csv_path.exists():
        return None

    df = pd.read_csv(csv_path, parse_dates=["date"])
    df = df.set_index("date").sort_index()
    df = df.loc[(df.index >= start_date) & (df.index <= end_date)]
    if df.empty:
        return None

    for col in ("market_cap", "pe", "pb", "roe", "turnover"):
        if col not in df.columns:
            df[col] = float("nan")

    return PandasFundamentalData(dataname=df, name=symbol)
