# 快速开始指南

## 概述

这个项目实现了完整的A股小市值量化交易策略，包括：
- 数据获取与预处理
- 基于流通市值的选股
- 使用backtrader的回测框架
- 性能分析与可视化
- 实时交易信号生成

## 项目结构速查

```
strategy/
├── data/                          # 数据文件存储
├── src/
│   ├── config.py                 # 全局配置（修改策略参数在这里）
│   ├── logging_config.py         # 日志配置
│   ├── utils.py                  # 工具函数
│   ├── data_fetcher/             # 数据获取
│   │   ├── index_fetcher.py      # 获取指数成分
│   │   ├── stock_data_fetcher.py # 获取OHLC数据
│   │   └── metrics_fetcher.py    # 获取股票指标
│   ├── strategy/                 # 策略模块
│   │   ├── stock_selector.py     # 选股器
│   │   └── backtrader_strategy.py# 回测策略
│   ├── data_preprocessor.py      # 数据预处理
│   ├── backtest_runner.py        # 回测执行
│   ├── analyzer.py               # 结果分析
│   └── live_trader/              # 实时交易
│       ├── signal_generator_live.py
│       └── execution_template.py
├── outputs/                       # 回测结果输出
├── requirements.txt               # Python依赖
└── README.md                      # 项目说明
```

## 安装与设置

### 1. 创建虚拟环境（推荐）

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

**关键依赖版本说明：**
- `pandas >= 2.0.0` - 数据处理
- `akshare >= 1.14.0` - A股数据源（免费，无需API Key）
- `backtrader >= 1.9.76` - 回测框架
- `matplotlib/seaborn` - 可视化

### 3. 配置项目（可选）

编辑 `src/config.py` 修改策略参数：

```python
# 调仓周期
REBALANCE_PERIOD_DAYS = 5  

# 持仓数量
NUM_STOCKS = 3

# 回测时间范围
BACKTEST_START_DATE = "20220101"
BACKTEST_END_DATE = "20241231"

# 手续费
COMMISSION_BUY = 0.0003  # 0.03‰
COMMISSION_SELL = 0.0013  # 0.13‰
```

## 执行步骤

### 完整流程（约30分钟）

#### Step 1: 获取指数成分股 (~2分钟)

```bash
python -m src.data_fetcher.index_fetcher
```

**输出：** `data/index_constituents.csv` - 10大指数成分股列表

#### Step 2: 批量下载日线数据 (~10-15分钟)

> ⚠️ 这一步会从akshare批量下载大量数据，因为涉及网络请求，可能较慢。

```bash
python -m src.data_fetcher.stock_data_fetcher
```

**输出：** `data/raw_ohlc.parquet` - 原始OHLC数据

**如果遇到速率限制：**
- 修改 `config.py` 中的 `AKSHARE_RATE_LIMIT` 为更大的值（如1.0秒）
- 或重新运行脚本（会自动重试）

#### Step 3: 获取股票指标 (~3-5分钟)

```bash
python -m src.data_fetcher.metrics_fetcher
```

**输出：** `data/stock_metrics.csv` - 股票流通市值、PE等指标

#### Step 4: 数据预处理与清洁 (~1分钟)

```bash
python -m src.data_preprocessor
```

**输出：**
- `data/clean_ohlc.parquet` - 清洁OHLC数据
- `data/clean_metrics.csv` - 过滤后的指标

**过滤条件应用：**
- ✓ 上市时间 > 365天
- ✓ PE TTM > 0
- ✓ 流通市值 > 0
- ✓ 移除所有NaN数据

#### Step 5: 生成每日选股信号 (~2分钟)

```bash
python -m src.strategy.stock_selector
```

**输出：** `data/daily_signals.csv` - 每个交易日的选股结果

**信号内容：**
- 日期 | 股票代码 | 权重（等权，=0.333）
- 每日恰好3只股票

#### Step 6: 运行回测 (~5分钟)

```bash
python -m src.backtest_runner
```

**输出：**
- `outputs/backtest_report.txt` - 回测性能报告
- `outputs/trade_log.csv` - 详细交易记录

**报告包含：**
- 初始/最终资金
- 总收益率
- 交易次数

#### Step 7: 生成分析图表 (~2分钟)

```bash
python -m src.analyzer
```

**输出：**
- `outputs/equity_curve.png` - 权益曲线
- `outputs/returns_heatmap.png` - 月度收益热力图
- `outputs/drawdown.png` - 回撤曲线

### 快速运行（所有步骤）

创建一个批处理脚本 `run_full_backtest.py`：

```python
#!/usr/bin/env python
"""完整回测流程"""

import subprocess
import sys

steps = [
    ("数据获取 - 指数成分股", "python -m src.data_fetcher.index_fetcher"),
    ("数据获取 - OHLC数据", "python -m src.data_fetcher.stock_data_fetcher"),
    ("数据获取 - 股票指标", "python -m src.data_fetcher.metrics_fetcher"),
    ("数据预处理", "python -m src.data_preprocessor"),
    ("生成选股信号", "python -m src.strategy.stock_selector"),
    ("运行回测", "python -m src.backtest_runner"),
    ("生成分析报告", "python -m src.analyzer"),
]

for name, cmd in steps:
    print(f"\n{'='*60}")
    print(f"[开始] {name}")
    print(f"{'='*60}")
    
    result = subprocess.run(cmd.split(), shell=False)
    
    if result.returncode != 0:
        print(f"[失败] {name}")
        sys.exit(1)
    
    print(f"[完成] {name}")

print(f"\n{'='*60}")
print("✓ 所有步骤完成!")
print(f"{'='*60}")
print("\n输出文件：")
print("  回测报告: outputs/backtest_report.txt")
print("  交易记录: outputs/trade_log.csv")
print("  权益曲线: outputs/equity_curve.png")
print("  回撤曲线: outputs/drawdown.png")
print("  收益热图: outputs/returns_heatmap.png")
```

运行：
```bash
python run_full_backtest.py
```

## 实时交易应用（后续扩展）

### 生成今日信号

```python
from src.live_trader.signal_generator_live import LiveSignalGenerator

generator = LiveSignalGenerator('data/clean_metrics.csv')
signals = generator.generate_today_signals()
print(signals)
```

### 执行交易信号

```python
from src.live_trader.execution_template import TradeExecutor

# 使用模拟Broker测试
executor = TradeExecutor(broker_type='mock')
executor.execute_signals(signals)

# 连接真实Broker (以tushare为例)
# executor = TradeExecutor(broker_type='tushare', token='your_token')
```

## 常见问题

### Q: 第2步（下载数据）很慢怎么办？

**A:** 这是正常的，因为需要从网络下载数百只股票3年的数据。建议：
1. 首次运行耐心等待（可后台运行）
2. 后续可以注释掉此步骤，复用数据
3. 修改 `config.py` 的 `SAMPLE_SIZE` 参数，仅处理部分数据测试

### Q: 无法连接akshare怎么办？

**A:** 检查：
1. 网络连接是否正常
2. 是否被ISP限流（修改 `AKSHARE_RATE_LIMIT` 为更大值）
3. 更新akshare库：`pip install -U akshare`

### Q: 想修改策略参数（如持仓数量、调仓周期）怎么办？

**A:** 编辑 `src/config.py`，然后重新运行从Step 5（生成信号）开始：
```bash
python -m src.strategy.stock_selector
python -m src.backtest_runner
python -m src.analyzer
```

### Q: 如何在自己的broker上实时交易？

**A:** 
1. 编辑 `src/live_trader/execution_template.py`，添加你的broker API实现
2. 继承 `BrokerAPI` 类，实现 `place_order()`, `get_positions()` 等方法
3. 使用 `TradeExecutor(broker_type='your_broker')` 执行信号

## 调整策略

### 1. 修改持仓数量

编辑 `src/config.py`：
```python
NUM_STOCKS = 5  # 改为5只
```

重新运行 Step 5-7。

### 2. 改变调仓频率

```python
REBALANCE_PERIOD_DAYS = 10  # 改为10天
```

### 3. 添加额外的选股因子

编辑 `src/strategy/stock_selector.py` 中的 `select_stocks_for_date()` 方法：

```python
# 不仅按流通市值，还按PE和动量因子
day_metrics['score'] = (
    day_metrics['float_market_cap'] / day_metrics['float_market_cap'].max() * 0.5 +
    (1 - day_metrics['pe_ttm'] / day_metrics['pe_ttm'].max()) * 0.3 +
    # 添加其他因子...
)
selected = day_metrics.nsmallest(NUM_STOCKS, 'score')
```

### 4. 更改回测时间范围

```python
BACKTEST_START_DATE = "20230101"
BACKTEST_END_DATE = "20231231"
```

然后重新运行 Step 4-7。

## 投资提示

⚠️ **免责声明**
- 本项目仅供学习和研究使用，**不构成投资建议**
- 回测结果不代表未来表现
- 实盘交易前请充分压力测试和风险评估
- 交易有风险，使用策略需谨慎

## 技术支持

- 遇到问题请查看日志文件：`logs/strategy_*.log`
- 检查数据质量：`print_dataframe_info()` 函数可显示详细信息
- 添加 `DEBUG=True` 环境变量获取更多日志

## 下一步

1. ✅ 完成基础回测（本指南）
2. ⏳ 对比不同策略参数的效果
3. ⏳ 添加更多因子（质量、动量、成长）
4. ⏳ 实现风控模块（止盈止损）
5. ⏳ 连接实盘broker，进行纸面交易
6. ⏳ 实盘运行（需审慎评估）

---

**祝你回测愉快！** 📈

如有问题欢迎反馈。
