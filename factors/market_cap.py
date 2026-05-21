import math

from factors.base import BaseFactor


class MarketCapFactor(BaseFactor):
    """市值因子：返回 -log(流通市值)，小市值得分更高（小盘风格）。"""

    name = "market_cap"

    def compute(self, data) -> float:
        mc = data.market_cap[0]
        if mc != mc or mc <= 0:   # NaN 或非正值
            return float("nan")
        return -math.log(mc)
