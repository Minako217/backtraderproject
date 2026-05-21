from abc import ABC, abstractmethod


class BaseFactor(ABC):
    """因子基类：所有自定义因子需继承此类并实现 compute()。"""

    name: str = "base"

    @abstractmethod
    def compute(self, data) -> float:
        """根据传入的标的数据计算因子值，返回单个标量得分。"""
        raise NotImplementedError
