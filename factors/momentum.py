from factors.base import BaseFactor


class MomentumFactor(BaseFactor):
    """N 日动量：close[t] / close[t-N] - 1。值越大代表越强势。"""

    name = "momentum"

    def __init__(self, lookback: int = 20):
        self.lookback = lookback

    def compute(self, data) -> float:
        if len(data) <= self.lookback:
            return float("nan")
        past = data.close[-self.lookback]
        if past == 0:
            return float("nan")
        return data.close[0] / past - 1.0
