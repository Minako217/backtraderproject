from factors.base import BaseFactor


class PBFactor(BaseFactor):
    """PB 因子：低 PB 得分高。负 PB 或超过 pb_cap 的视为无效。"""

    name = "pb"

    def __init__(self, pb_cap: float = 20.0):
        self.pb_cap = pb_cap

    def compute(self, data) -> float:
        pb = data.pb[0]
        if pb != pb or pb <= 0 or pb > self.pb_cap:
            return float("nan")
        return -pb
