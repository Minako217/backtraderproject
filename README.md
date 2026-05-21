# 多因子选股轮动策略（Backtrader）

基于 [Backtrader](https://www.backtrader.com/) 框架与 [akshare](https://akshare.akfamily.xyz/) 数据接口实现的 A 股多因子选股轮动回测系统。每月（或每周）对沪深 300 成分股进行多因子横截面打分，取综合得分前 N 名等权持有，到下一调仓日重新评估并换仓。

---

## 一、项目简介

| 维度 | 说明 |
| ---- | ---- |
| 标的池 | 沪深 300 成分股（默认；可替换为其它指数成分） |
| 数据来源 | akshare（行情 + 基本面） |
| 回测引擎 | Backtrader |
| 调仓周期 | 月度（可改为周度） |
| 选股方式 | 多因子横截面 Rank 百分位 → 加权求和 → 取 Top N |
| 仓位管理 | 等权（每只 5%，可配置） |
| 配置方式 | YAML 集中管理 |

适用场景：A 股量化策略原型搭建、因子有效性验证、组合回测对比。

---

## 二、核心功能

### 1. 数据层

- 自动抓取沪深 300 成分股列表
- 后复权日线行情（`stock_zh_a_hist`）
- 日频估值数据：PE_TTM / PB / 总市值（`stock_a_indicator_lg`）
- 季度财务数据：ROE（`stock_financial_abstract`），向前填充至每日
- 日频换手率（随行情接口直接获取）
- 落地为单只标的一个 CSV，加载与回测解耦

### 2. 因子层

内置 7 个因子，所有因子统一遵循「值越大得分越高」约定（方向通过取负或反向构造在 `compute()` 中处理）：

| 因子 | 方向 | 含义 | 计算 |
| ---- | ---- | ---- | ---- |
| `momentum`   | 高=好 | N 日动量 | `close[0]/close[-N] - 1` |
| `market_cap` | 低=好 | 小盘风格 | `-log(流通市值)` |
| `pe`         | 低=好 | 低估值 | `-pe`（剔除 ≤0 与 > `pe_cap`） |
| `pb`         | 低=好 | 低估值 | `-pb`（剔除 ≤0 与 > `pb_cap`） |
| `roe`        | 高=好 | 质量 | 直接取 ROE |
| `volatility` | 低=好 | 低波动 | `-std(N日收益率)` |
| `turnover`   | 低=好 | 低关注度/冷门股 | `-avg(N日换手率)` |

继承 `factors.base.BaseFactor` 即可扩展自定义因子。

### 3. 策略层

- `MultiFactorRotation`：核心轮动策略，封装调仓判定、打分聚合与下单流程
- 横截面 Rank 百分位标准化：消除量纲差异，对极端值天然鲁棒
- 调仓日识别：基于「上一交易日所在月/周是否变化」自动锁定每月（或每周）首个交易日

### 4. 执行层

- 卖出：当前持仓中不在新目标池的标的执行 `self.close()`
- 买入：新目标池中未持仓的标的 `self.order_target_percent()` 等权分配
- 交易明细输出：通过 `notify_order` 回调，每笔订单成交后打印「日期 / 股票代码 / 买卖方向 / 成交价 / 成交数量 / 单笔成交额 / 手续费」，并实时累计 **总成交额**（买入与卖出均计入），便于观察换仓对资金流动规模的影响
- 回测结束时由 `stop()` 输出成交额汇总：成交笔数、买入累计成交额、卖出累计成交额、总成交额

#### 4.1 总成交额定义与计算

> 总成交额 = Σ |成交价 × 成交数量|（每笔买入与卖出均累加，方向不抵消）

每笔订单对总成交额的影响等于其单笔成交金额（绝对值），由 `strategies/multi_factor.py` 中的 `notify_order()` 在订单 `Completed` 时累计到 `self._total_turnover`，并打印增量与最新累计值。

| 操作类型 | 触发时机 | 单笔成交额 | 对总成交额影响 |
| ---- | ---- | ---- | ---- |
| 买入（建仓） | 标的进入新目标池且原本未持仓 | `成交价 × 买入数量` | `+ 成交额` |
| 卖出（清仓） | 持仓标的跌出新目标池 | `成交价 × 卖出数量` | `+ 成交额` |
| 调仓（同向加减仓） | `order_target_percent` 维持目标权重时的微调 | `成交价 × |变动数量|` | `+ 成交额` |

注意：总成交额是「交易规模」指标，不等于盈亏；它会随调仓频率、持仓数 `top_n`、调仓换手率上升而上升，是评估策略隐性成本（佣金、滑点、冲击成本）的重要基础。

---

## 三、安装部署

### 1. 环境要求

- Python ≥ 3.10（使用了 `str | Path` 等 PEP 604 类型语法）
- macOS / Linux / Windows 均可

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

依赖清单：

```
backtrader>=1.9.78
pandas>=2.0.0
numpy>=1.24.0
matplotlib>=3.7.0
pyyaml>=6.0
akshare>=1.12.0
```

### 3. 拉取数据（首次运行必做）

```bash
python -m utils.akshare_download
```

执行过程：

1. 抓取沪深 300 成分股列表 → `data/universe.csv`
2. 逐只抓取后复权日线 + PE/PB/市值 + 季度 ROE → `data/raw/{symbol}.csv`

> 沪深 300 共 300 只标的，全量首次抓取耗时约 10–20 分钟（含 0.3 秒请求间隔以避免被限流）。已存在的 CSV 会自动跳过，可中断续跑。

### 4. 运行回测

```bash
python main.py
```

---

## 四、基本使用示例

### 1. 修改回测参数

编辑 [`config/config.yaml`](config/config.yaml)：

```yaml
backtest:
  start_date: "2020-01-01"
  end_date: "2024-12-31"
  initial_cash: 1000000
  commission: 0.0003
  slippage: 0.001

strategy:
  rebalance_period: "monthly"   # weekly / monthly
  top_n: 20
  position_pct: 0.05

factors:
  - name: momentum
    weight: 0.20
    lookback: 20
  - name: market_cap
    weight: 0.15
  - name: pe
    weight: 0.15
    pe_cap: 200
  - name: pb
    weight: 0.10
    pb_cap: 20
  - name: roe
    weight: 0.20
  - name: volatility
    weight: 0.10
    lookback: 20
  - name: turnover
    weight: 0.10
    lookback: 20

universe:
  source: "akshare"
  path: "data/universe.csv"
```

### 2. 只用部分因子

只保留你关心的因子条目，删掉其余即可。例如只跑「动量 + 小市值」：

```yaml
factors:
  - name: momentum
    weight: 0.5
    lookback: 20
  - name: market_cap
    weight: 0.5
```

### 3. 切换调仓频率

```yaml
strategy:
  rebalance_period: "weekly"   # 改为每周首个交易日调仓
```

### 4. 新增自定义因子

1) 在 `factors/` 下新建 `my_factor.py`：

```python
from factors.base import BaseFactor

class MyFactor(BaseFactor):
    name = "my_factor"

    def compute(self, data) -> float:
        # 自行实现：返回标量得分（NaN 表示无效）
        return float(data.close[0] - data.close[-5])
```

2) 在 [`main.py`](main.py) 的 `FACTOR_REGISTRY` 中注册：

```python
"my_factor": lambda c: MyFactor(),
```

3) 在 config 的 `factors` 中加入：

```yaml
- name: my_factor
  weight: 0.10
```

### 5. 预期输出

```
已加载 287 / 300 只股票数据
初始资金: 1000000.00
[2020-02-03] 买入 600519 | 价格=1083.50 数量=46 成交额=49,841.00 手续费=14.95 | 总成交额: 0.00 → 49,841.00 (+49,841.00)
[2020-02-03] 买入 000858 | 价格=109.20 数量=458 成交额=50,013.60 手续费=15.00 | 总成交额: 49,841.00 → 99,854.60 (+50,013.60)
...
[2020-03-02] 卖出 600519 | 价格=1145.20 数量=46 成交额=52,679.20 手续费=15.80 | 总成交额: 985,210.40 → 1,037,889.60 (+52,679.20)
[2020-03-02] 买入 002415 | 价格=38.65 数量=1290 成交额=49,858.50 手续费=14.96 | 总成交额: 1,037,889.60 → 1,087,748.10 (+49,858.50)
...

========== 成交额汇总 ==========
成交笔数:       1284
买入累计成交额: 12,540,318.27
卖出累计成交额: 11,107,512.81
总成交额:       23,647,831.08
================================

最终账户价值: 1432805.46
```

输出说明：

- 每行交易动态：`[日期] 方向 股票代码 | 价格=... 数量=... 成交额=... 手续费=... | 总成交额: 旧值 → 新值 (+本笔增量)`
- 总成交额单调递增，每笔买入或卖出都会使其增加「单笔成交额」
- 汇总段落给出：成交笔数、买入累计、卖出累计、总成交额（买入 + 卖出）
- 总成交额 ≫ 初始资金是正常现象：100 万本金跨多次月度换仓，资金被反复使用，累计成交额可以达到本金的几十倍

---

## 五、目录结构

```
backtraderproject/
├── README.md                    # 项目说明（本文件）
├── 需求梳理.md                  # 产品/需求文档
├── requirements.txt             # Python 依赖
├── main.py                      # 回测入口
│
├── config/
│   └── config.yaml              # 回测/策略/因子/股票池 配置
│
├── data/
│   ├── universe.csv             # 股票池列表（download 生成）
│   └── raw/                     # 单只标的日线 CSV（download 生成）
│       ├── 000001.csv
│       ├── 000002.csv
│       └── ...
│
├── factors/                     # 因子定义
│   ├── __init__.py
│   ├── base.py                  # BaseFactor 抽象基类
│   ├── momentum.py              # 动量因子
│   ├── market_cap.py            # 市值因子
│   ├── pe.py                    # PE 估值因子
│   ├── pb.py                    # PB 估值因子
│   ├── roe.py                   # ROE 质量因子
│   ├── volatility.py            # 波动率因子
│   └── turnover.py              # 换手率因子
│
├── strategies/                  # 策略实现
│   ├── __init__.py
│   └── multi_factor.py          # MultiFactorRotation 策略类
│
├── utils/                       # 工具模块
│   ├── __init__.py
│   ├── data_loader.py           # CSV → backtrader DataFeed
│   └── akshare_download.py      # akshare 数据抓取脚本
│
└── results/                     # 回测结果输出目录（预留）
```

---

## 六、设计要点

### 1. 打分聚合方式

每个因子在每个调仓日做横截面排序，取 Rank 百分位 `(i+1)/n`（升序，i 从 0 起），再按权重加权求和。这种方式相对于 Z-score 标准化具有以下优势：

- 对极端值（PE 异常高、ROE 异常低）天然鲁棒
- 不受因子数值量纲差异影响
- 缺失值自然剔除（不参与排名即可）

### 2. 调仓日识别

```python
def _is_rebalance_day(self) -> bool:
    dt = self.datas[0].datetime.date(0)
    if self.p.rebalance_period == "monthly":
        if dt.month != self._current_month:
            self._current_month = dt.month
            return True
        return False
    ...
```

通过对比当前 K 线日期与上次记录的月（或周），自动锁定每月（或每周）首个交易日，无需手动维护交易日历。

### 3. 数据 / 策略解耦

- 数据抓取（`akshare_download.py`）一次执行，CSV 落地
- 回测（`main.py`）读取 CSV → 构造 DataFeed → 进入 Backtrader
- 任意一方改动不影响另一方，便于离线调试与因子迭代

---

## 七、后续可扩展方向

- 引入 `bt.analyzers.Returns/SharpeRatio/DrawDown` 输出年化收益、夏普、最大回撤等指标
- 支持因子中性化（行业中性、市值中性）
- 支持因子 IC 分析与单因子有效性测试
- 支持组合优化（凸优化最小化跟踪误差 / 风险预算）
- 支持多账户、对冲（融券或股指期货）回测
- 引入断点续跑的数据下载机制（按 symbol 缓存失败列表）

---

## 八、参考

- Backtrader 官方文档：<https://www.backtrader.com/docu/>
- akshare 文档：<https://akshare.akfamily.xyz/>
