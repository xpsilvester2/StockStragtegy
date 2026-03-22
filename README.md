# A-股小市值策略量化交易系统

**目标**: 开发完整的A股小市值策略（基于流通市值因子），包括数据获取、选股、回测和实时信号生成。

## 策略概述

### 选股逻辑
- **股票池**: A股主板、创业板、科创板（10大主流宽基指数成分股）
- **基础过滤**: 
  - 上市时间 > 1年 (list_days > 365)
  - 非停牌 (suspended = 0)
  - 非ST (st_status = 0)
  - 市盈率 > 0 (pe_ttm > 0)
- **评分因子**: 流通市值（float_market_cap，从小到大）
- **持仓构建**: 选取流通市值最小的3只股票，等权重配置

### 调仓与回测
- **调仓频率**: 每5个交易日调仕一次
- **持仓数量**: 3只股票
- **仓位分配**: 等权重（每只1/3）
- **回测区间**: 2022-01-01 至 2024-12-31（日频）
- **买卖价格**: 开盘价
- **手续费**: 买0.03‰、卖0.13‰，最低5元

## 项目结构

```
d:\project\strategy/
├── data/                          # 数据存储
│   ├── index_constituents.csv     # 指数成分股
│   ├── raw_ohlc.parquet          # 原始OHLC数据
│   ├── stock_metrics.csv          # 股票指标
│   ├── clean_ohlc.parquet         # 清洗后OHLC
│   ├── clean_metrics.csv          # 清洗后指标
│   └── daily_signals.csv          # 每日选股信号
├── src/
│   ├── data_fetcher/              # 数据获取模块
│   │   ├── index_fetcher.py       # 获取指数成分
│   │   ├── stock_data_fetcher.py  # 获取OHLC数据
│   │   └── metrics_fetcher.py     # 获取股票指标
│   ├── strategy/                  # 策略模块
│   │   ├── stock_selector.py      # 选股器
│   │   └── backtrader_strategy.py # Backtrader策略
│   ├── data_preprocessor.py       # 数据预处理
│   ├── backtest_runner.py         # 回测运行器
│   ├── analyzer.py                # 分析与可视化
│   ├── config.py                  # 配置
│   └── live_trader/               # 实时交易（v2）
│       ├── signal_generator_live.py
│       └── execution_template.py
├── tests/                         # 单元测试
├── outputs/                       # 输出结果
│   ├── backtest_report.txt        # 回测报告
│   ├── trade_log.csv              # 交易记录
│   ├── equity_curve.png           # 权益曲线
│   └── returns_heatmap.png        # 月度收益热力图
├── requirements.txt               # 依赖列表
├── .gitignore                     # Git忽略
└── README.md                      # (本文件)
```

## 快速开始

### 1. 环境设置
```bash
# 创建虚拟环境（Python 3.10+）
python -m venv venv
venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 2. 数据获取 (Phase 2)
```bash
python -m src.data_fetcher.index_fetcher
python -m src.data_fetcher.stock_data_fetcher
python -m src.data_fetcher.metrics_fetcher
python -m src.data_preprocessor
```

### 3. 生成选股信号 (Phase 3)
```bash
python -m src.strategy.stock_selector
```

### 4. 运行回测 (Phase 3)
```bash
python -m src.backtest_runner
```

### 5. 分析结果 (Phase 4)
```bash
python -m src.analyzer
```

结果将生成在 `outputs/` 目录下。

## 依赖说明

| 库 | 用途 |
|----|-----|
| **akshare** | A股数据获取 (OHLC、指数成分、指标) |
| **backtrader** | 轻量级回测框架 |
| **pandas/numpy** | 数据处理 |
| **matplotlib/seaborn** | 可视化 |
| **pyarrow** | Parquet格式支持 |

## 开发计划

- [ ] Phase 1: 项目初始化 ✓
- [ ] Phase 2: 数据获取与预处理 (Step 2-5)
  - [ ] 获取指数成分股
  - [ ] 批量下载OHLC数据
  - [ ] 获取股票指标
  - [ ] 数据清洗与过滤
- [ ] Phase 3: 策略实现 (Step 6-9)
  - [ ] 选股器
  - [ ] Backtrader策略
  - [ ] 回测执行
  - [ ] 交易记录与指标
- [ ] Phase 4: 分析与可视化 (Step 10)
  - [ ] 权益曲线
  - [ ] 收益分析
  - [ ] 风险指标
- [ ] Phase 5: 实时交易 (Step 11-12)
  - [ ] 信号生成器
  - [ ] 执行接口

## 核心设计决策

1. **数据源**: akshare (免费、无API Key、速率限制友好)
2. **回测框架**: backtrader (轻量、Python原生、易扩展)
3. **存储格式**: 
   - OHLC: Parquet (压缩、读写快)
   - 信号/报告: CSV (易调试)
4. **指数覆盖**: 10大CSI/SSE指数 (覆盖全市场、所有市值段)
5. **调仓周期**: 5交易日（平衡换仓成本与跟踪效果）
6. **佣金模型**: 0.03% / 0.13% + 5元最低 (符合A股实际)

## 未来扩展

1. **多因子版本**: 增加PE、动量、质量等因子，设计评分管道
2. **风险管理**: 止盈止损、仓位动态调整
3. **实时执行**: 接入tushare/TWS等broker API
4. **性能优化**: 并行数据获取、缓存管理、增量更新

## 常见问题

**Q: 为什么选择akshare而不是tushare?**
A: akshare完全免费且无需API Key，数据质量良好，适合回测。若日后需要实时数据或更高频率，可切换到tushare。

**Q: 能否添加止盈止损?**
A: 可以。在backtrader_strategy.py中扩展notify_order()逻辑，或使用backtrader内置的止损工具。

**Q: 如何改成其他频率（周、月）?**
A: 修改stock_data_fetcher.py中的period参数，同时调整backtest_runner.py的数据加载逻辑。

## 许可证

本项目仅供学习和研究使用，不构成投资建议。使用者自担风险。
