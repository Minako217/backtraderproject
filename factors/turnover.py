import math

from factors.base import BaseFactor


class TurnoverFactor(BaseFactor):
    """N 日平均换手率：低换手得分高（冷门股溢价/关注度低）。返回 -avg(turnover)。"""

    name = "turnover"

    def __init__(self, lookback: int = 20):
        self.lookback = lookback

    def compute(self, data) -> float:
        if len(data) < self.lookback:
            return float("nan")
        vals = [data.turnover[-i] for i in range(self.lookback)]
        vals = [v for v in vals if not math.isnan(v)]
        if not vals:
            return float("nan")
        return -sum(vals) / len(vals)
