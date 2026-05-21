from factors.base import BaseFactor


class PEFactor(BaseFactor):
    """PE 因子：低 PE 得分高。负 PE 或超过 pe_cap 的视为无效（排除出排名）。"""

    name = "pe"

    def __init__(self, pe_cap: float = 200.0):
        self.pe_cap = pe_cap

    def compute(self, data) -> float:
        pe = data.pe[0]
        if pe != pe or pe <= 0 or pe > self.pe_cap:
            return float("nan")
        return -pe
