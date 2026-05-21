from factors.base import BaseFactor


class ROEFactor(BaseFactor):
    """ROE 因子：净资产收益率越高得分越高。"""

    name = "roe"

    def compute(self, data) -> float:
        roe = data.roe[0]
        if roe != roe:
            return float("nan")
        return roe
