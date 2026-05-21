from pathlib import Path

import backtrader as bt
import yaml

from factors.market_cap import MarketCapFactor
from factors.momentum import MomentumFactor
from factors.pb import PBFactor
from factors.pe import PEFactor
from factors.roe import ROEFactor
from factors.turnover import TurnoverFactor
from factors.volatility import VolatilityFactor
from strategies.multi_factor import MultiFactorRotation
from utils.data_loader import load_feed, load_universe


ROOT = Path(__file__).parent
CONFIG_PATH = ROOT / "config" / "config.yaml"


FACTOR_REGISTRY = {
    "momentum":   lambda c: MomentumFactor(lookback=c.get("lookback", 20)),
    "market_cap": lambda _c: MarketCapFactor(),
    "pe":         lambda c: PEFactor(pe_cap=c.get("pe_cap", 200.0)),
    "pb":         lambda c: PBFactor(pb_cap=c.get("pb_cap", 20.0)),
    "roe":        lambda _c: ROEFactor(),
    "volatility": lambda c: VolatilityFactor(lookback=c.get("lookback", 20)),
    "turnover":   lambda c: TurnoverFactor(lookback=c.get("lookback", 20)),
}


def load_config(path: Path = CONFIG_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_factors(specs: list[dict]) -> list:
    """根据 config 构造 [(factor_instance, weight), ...]。"""
    factors = []
    for spec in specs:
        name = spec["name"]
        if name not in FACTOR_REGISTRY:
            print(f"[warn] 未识别的因子: {name}，已跳过")
            continue
        factors.append((FACTOR_REGISTRY[name](spec), spec["weight"]))
    return factors


def main():
    cfg = load_config()
    bt_cfg = cfg["backtest"]
    st_cfg = cfg["strategy"]

    cerebro = bt.Cerebro()
    cerebro.broker.setcash(bt_cfg["initial_cash"])
    cerebro.broker.setcommission(commission=bt_cfg["commission"])

    universe_path = ROOT / cfg["universe"]["path"]
    symbols = load_universe(universe_path)
    loaded = 0
    for sym in symbols:
        feed = load_feed(sym, bt_cfg["start_date"], bt_cfg["end_date"])
        if feed is not None:
            cerebro.adddata(feed, name=sym)
            loaded += 1
    print(f"已加载 {loaded} / {len(symbols)} 只股票数据")

    cerebro.addstrategy(
        MultiFactorRotation,
        top_n=st_cfg["top_n"],
        position_pct=st_cfg["position_pct"],
        rebalance_period=st_cfg["rebalance_period"],
        factors=build_factors(cfg["factors"]),
    )

    print(f"初始资金: {cerebro.broker.getvalue():.2f}")
    cerebro.run()
    print(f"最终账户价值: {cerebro.broker.getvalue():.2f}")


if __name__ == "__main__":
    main()
