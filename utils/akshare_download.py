"""使用 akshare 拉取沪深300成分股 + 行情 + 基本面（PE/PB/市值/ROE/换手率）。

运行方式：
    python -m utils.akshare_download
"""
import time
from pathlib import Path

import akshare as ak
import pandas as pd


ROOT = Path(__file__).parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
UNIVERSE_CSV = DATA_DIR / "universe.csv"


# ---------------------------------------------------------------------------
# 股票池
# ---------------------------------------------------------------------------
def fetch_hs300_universe() -> pd.DataFrame:
    """获取沪深300成分股列表。"""
    try:
        df = ak.index_stock_cons_csindex(symbol="000300")
        df = df[["成分券代码", "成分券名称"]].rename(
            columns={"成分券代码": "symbol", "成分券名称": "name"}
        )
    except Exception:
        df = ak.index_stock_cons(symbol="000300")
        df = df[["品种代码", "品种名称"]].rename(
            columns={"品种代码": "symbol", "品种名称": "name"}
        )
    df["symbol"] = df["symbol"].astype(str).str.zfill(6)
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# 单只标的数据拉取
# ---------------------------------------------------------------------------
def fetch_price_history(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    """日线（后复权）含换手率。"""
    df = ak.stock_zh_a_hist(
        symbol=symbol,
        period="daily",
        start_date=start_date.replace("-", ""),
        end_date=end_date.replace("-", ""),
        adjust="qfq",
    )
    if df.empty:
        return df
    df = df.rename(columns={
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "换手率": "turnover",
    })
    keep = ["date", "open", "high", "low", "close", "volume", "turnover"]
    df = df[[c for c in keep if c in df.columns]].copy()
    df["date"] = pd.to_datetime(df["date"])
    df["openinterest"] = 0
    if "turnover" not in df.columns:
        df["turnover"] = float("nan")
    return df


def fetch_indicators(symbol: str) -> pd.DataFrame:
    """获取日度 PE_TTM / PB / 总市值。返回列：date, pe, pb, market_cap。"""
    try:
        df = ak.stock_a_indicator_lg(symbol=symbol)
    except Exception:
        return pd.DataFrame(columns=["date", "pe", "pb", "market_cap"])

    if df is None or df.empty:
        return pd.DataFrame(columns=["date", "pe", "pb", "market_cap"])

    df = df.rename(columns={
        "trade_date": "date",
        "pe_ttm": "pe",
        "total_mv": "market_cap",
    })
    df["date"] = pd.to_datetime(df["date"])
    return df[["date", "pe", "pb", "market_cap"]].copy()


def fetch_roe_series(symbol: str) -> pd.Series:
    """获取季度 ROE 序列（指数为报告期日期）。失败返回空 Series。"""
    try:
        df = ak.stock_financial_abstract(symbol=symbol)
    except Exception:
        return pd.Series(dtype=float)

    if df is None or df.empty:
        return pd.Series(dtype=float)

    indicator_col = "指标" if "指标" in df.columns else df.columns[0]
    mask = df[indicator_col].astype(str).str.contains("净资产收益率", na=False)
    if not mask.any():
        return pd.Series(dtype=float)
    row = df[mask].iloc[0]

    data = {}
    for col, val in row.items():
        if col == indicator_col:
            continue
        try:
            dt = pd.to_datetime(col)
        except Exception:
            continue
        num = pd.to_numeric(val, errors="coerce")
        if pd.notna(num):
            data[dt] = float(num)

    if not data:
        return pd.Series(dtype=float)
    return pd.Series(data).sort_index()


def fetch_history(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    """整合行情 + PE/PB/市值 + ROE，返回完整每日 DataFrame。"""
    df_price = fetch_price_history(symbol, start_date, end_date)
    if df_price.empty:
        return df_price

    df_ind = fetch_indicators(symbol)
    if not df_ind.empty:
        df = df_price.merge(df_ind, on="date", how="left")
    else:
        df = df_price.copy()
        for c in ("pe", "pb", "market_cap"):
            df[c] = float("nan")

    df = df.sort_values("date").set_index("date")
    roe = fetch_roe_series(symbol)
    if not roe.empty:
        df["roe"] = roe.reindex(df.index, method="ffill").values
    else:
        df["roe"] = float("nan")

    return df.reset_index()


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main(start_date: str = "2020-01-01", end_date: str = "2024-12-31",
         sleep_sec: float = 0.3):
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/2] 抓取沪深300成分股列表 ...")
    universe = fetch_hs300_universe()
    universe.to_csv(UNIVERSE_CSV, index=False)
    print(f"      共 {len(universe)} 只标的，已写入 {UNIVERSE_CSV}")

    print(f"[2/2] 抓取行情 + 基本面（{start_date} ~ {end_date}）...")
    for i, sym in enumerate(universe["symbol"]):
        out_path = RAW_DIR / f"{sym}.csv"
        if out_path.exists():
            print(f"  [{i + 1}/{len(universe)}] {sym} 已存在，跳过")
            continue
        try:
            df = fetch_history(sym, start_date, end_date)
            if df.empty:
                print(f"  [{i + 1}/{len(universe)}] {sym} 无数据")
                continue
            df.to_csv(out_path, index=False)
            print(f"  [{i + 1}/{len(universe)}] {sym} 写入 {len(df)} 行")
        except Exception as e:
            print(f"  [{i + 1}/{len(universe)}] {sym} 失败: {e}")
        time.sleep(sleep_sec)


if __name__ == "__main__":
    main()
