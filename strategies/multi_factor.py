import backtrader as bt
import numpy as np


class MultiFactorRotation(bt.Strategy):
    """多因子选股月度/周度轮动策略。"""

    params = dict(
        top_n=20,
        position_pct=0.05,
        rebalance_period="monthly",   # weekly / monthly
        factors=None,                  # list[(BaseFactor, weight)]
    )

    def __init__(self):
        self._current_month = None
        self._current_week = None
        # 成交额统计：买入成交额、卖出成交额、累计总成交额
        self._buy_turnover = 0.0
        self._sell_turnover = 0.0
        self._total_turnover = 0.0
        self._trade_count = 0

    def notify_order(self, order):
        """订单成交回调：打印买入/卖出明细，并累计总成交额。

        总成交额 = Σ |成交价 × 成交数量|（买卖均计入）
        每笔订单成交后输出本笔操作金额、对总成交额的增量及最新累计值。
        """
        if order.status != order.Completed:
            return

        dt = self.datas[0].datetime.date(0).isoformat()
        sym = order.data._name
        price = order.executed.price
        size = order.executed.size              # 买入为正，卖出为负
        amount = abs(price * size)              # 单笔成交额（绝对值）
        comm = order.executed.comm

        self._trade_count += 1
        prev_total = self._total_turnover
        self._total_turnover += amount

        if order.isbuy():
            self._buy_turnover += amount
            action = "买入"
        else:
            self._sell_turnover += amount
            action = "卖出"

        print(
            f"[{dt}] {action} {sym} | 价格={price:.2f} 数量={int(abs(size))} "
            f"成交额={amount:,.2f} 手续费={comm:.2f} | "
            f"总成交额: {prev_total:,.2f} → {self._total_turnover:,.2f} "
            f"(+{amount:,.2f})"
        )

    def stop(self):
        """回测结束时输出成交额汇总。"""
        print("\n========== 成交额汇总 ==========")
        print(f"成交笔数:       {self._trade_count}")
        print(f"买入累计成交额: {self._buy_turnover:,.2f}")
        print(f"卖出累计成交额: {self._sell_turnover:,.2f}")
        print(f"总成交额:       {self._total_turnover:,.2f}")
        print("================================\n")

    def _is_rebalance_day(self) -> bool:
        dt = self.datas[0].datetime.date(0)
        if self.p.rebalance_period == "monthly":
            if dt.month != self._current_month:
                self._current_month = dt.month
                return True
            return False
        if self.p.rebalance_period == "weekly":
            iso = dt.isocalendar()
            wkey = (iso[0], iso[1])
            if wkey != self._current_week:
                self._current_week = wkey
                return True
            return False
        return False

    def next(self):
        if self._is_rebalance_day():
            self.rebalance()

    def rebalance(self):
        scores = self._score_universe()
        if not scores:
            return

        target_list = [sym for sym, _ in sorted(
            scores.items(), key=lambda kv: kv[1], reverse=True
        )[: self.p.top_n]]

        # 卖出：当前持仓中不在新目标的标的
        for data in self.datas:
            if self.getposition(data).size and data._name not in target_list:
                self.close(data=data)

        # 买入/调仓：等权分配
        for sym in target_list:
            data = self._get_data_by_name(sym)
            if data is not None:
                self.order_target_percent(data=data, target=self.p.position_pct)

    def _score_universe(self) -> dict:
        """计算每只标的的综合得分：rank 百分位 × 权重 求和。"""
        factor_specs = self.p.factors or []
        if not factor_specs:
            return {}

        raw = {}      # {factor_name: {symbol: value}}
        weights = {}
        for factor, weight in factor_specs:
            fvals = {}
            for data in self.datas:
                try:
                    fvals[data._name] = factor.compute(data)
                except Exception:
                    fvals[data._name] = float("nan")
            raw[factor.name] = fvals
            weights[factor.name] = weight

        ranks = {data._name: 0.0 for data in self.datas}
        for fname, fvals in raw.items():
            valid = [(s, v) for s, v in fvals.items() if not np.isnan(v)]
            if not valid:
                continue
            valid.sort(key=lambda kv: kv[1])   # 升序，值越大 rank 越高
            n = len(valid)
            for i, (s, _) in enumerate(valid):
                pct = (i + 1) / n
                ranks[s] += weights[fname] * pct

        return ranks

    def _get_data_by_name(self, name: str):
        for data in self.datas:
            if data._name == name:
                return data
        return None
