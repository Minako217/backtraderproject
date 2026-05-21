import numpy as np

from factors.base import BaseFactor


class VolatilityFactor(BaseFactor):
    """N 日日收益率波动率：std(daily_returns)。低波动得分高（返回 -std）。"""

    name = "volatility"

    def __init__(self, lookback: int = 20):
        self.lookback = lookback

    def compute(self, data) -> float:
        if len(data) <= self.lookback:
            return float("nan")
        closes = np.array([data.close[-i] for i in range(self.lookback + 1)])[::-1]
        if np.any(closes[:-1] == 0):
            return float("nan")
        returns = np.diff(closes) / closes[:-1]
        return -float(np.std(returns, ddof=1))
