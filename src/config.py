"""
配置文件 - 策略参数和系统设置
"""

import os
from pathlib import Path
from datetime import datetime

# ===================== 项目路径 =====================
PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
LOG_DIR = PROJECT_ROOT / "logs"

# 确保目录存在
for dir_path in [DATA_DIR, OUTPUTS_DIR, LOG_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# ===================== 数据文件路径 =====================
INDEX_CONSTITUENTS_FILE = DATA_DIR / "index_constituents.csv"
RAW_OHLC_FILE = DATA_DIR / "raw_ohlc.parquet"
STOCK_METRICS_FILE = DATA_DIR / "stock_metrics.csv"
CLEAN_OHLC_FILE = DATA_DIR / "clean_ohlc.parquet"
CLEAN_METRICS_FILE = DATA_DIR / "clean_metrics.csv"
DAILY_SIGNALS_FILE = DATA_DIR / "daily_signals.csv"

# ===================== 输出文件路径 =====================
BACKTEST_REPORT_FILE = OUTPUTS_DIR / "backtest_report.txt"
TRADE_LOG_FILE = OUTPUTS_DIR / "trade_log.csv"
EQUITY_CURVE_FILE = OUTPUTS_DIR / "equity_curve.png"
RETURNS_HEATMAP_FILE = OUTPUTS_DIR / "returns_heatmap.png"
DRAWDOWN_FILE = OUTPUTS_DIR / "drawdown.png"

# ===================== 策略参数 =====================
# 回测时间范围
BACKTEST_START_DATE = "20220101"
BACKTEST_END_DATE = "20241231"
BACKTEST_START_DATE_DISPLAY = "2022-01-01"
BACKTEST_END_DATE_DISPLAY = "2024-12-31"

# 选股参数
NUM_STOCKS = 3  # 每次调仓持股数量
POSITION_WEIGHT = 1.0 / NUM_STOCKS  # 等权重

# 调仓参数
REBALANCE_PERIOD_DAYS = 5  # 每5个交易日调仓
REBALANCE_PERIOD_TYPE = "交易日"

# 过滤条件
MIN_LISTING_DAYS = 365  # 上市时间 > 1年
MIN_PE_TTM = 0.0  # 市盈率 > 0

# ===================== 交易手续费（A股实际） =====================
COMMISSION_BUY = 0.0003  # 买入手续费 0.03‰
COMMISSION_SELL = 0.0013  # 卖出手续费 0.13‰
COMMISSION_MIN = 5.0  # 最低手续费 5元

# ===================== 指数配置 =====================
# 10大主流A股指数（覆盖所有板块和市值）
MAJOR_INDICES = {
    "000300": "沪深300",  # 大盘
    "000905": "中证500",  # 中盘
    "000852": "中证1000",  # 小盘
    "000016": "上证50",  # 超大盘
    "000903": "中证100",  # 大盘精选
    "399005": "中证500（深成）",  # 中盘
    "399100": "深证100",  # 深圳大盘
    "399006": "创业板指",  # 创业板
    "000688": "科创50",  # 科创板
    "000001": "上证指数",  # 主板
}

# ===================== 数据获取参数 =====================
AKSHARE_RATE_LIMIT = 0.5  # 请求间隔（秒），避免被限流
FETCH_TIMEOUT = 30  # 请求超时（秒）

# ===================== 日志配置 =====================
LOG_LEVEL = "INFO"
LOG_FORMAT = "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"

# ===================== 开发模式 =====================
DEBUG_MODE = os.getenv("DEBUG", "False").lower() == "true"
SAMPLE_SIZE = None  # 如在开发阶段只测试部分数据，设为如100；生产则为None


def get_log_file():
    """获取日志文件路径"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return LOG_DIR / f"strategy_{timestamp}.log"


if __name__ == "__main__":
    # 打印配置信息
    print("=== 项目配置 ===")
    print(f"项目根目录: {PROJECT_ROOT}")
    print(f"数据目录: {DATA_DIR}")
    print(f"输出目录: {OUTPUTS_DIR}")
    print(f"\n=== 策略参数 ===")
    print(f"回测时间: {BACKTEST_START_DATE_DISPLAY} 至 {BACKTEST_END_DATE_DISPLAY}")
    print(f"持仓数量: {NUM_STOCKS} 只")
    print(f"调仓周期: 每 {REBALANCE_PERIOD_DAYS} 个{REBALANCE_PERIOD_TYPE}")
    print(f"买卖手续费: {COMMISSION_BUY*10000:.2f}‰ / {COMMISSION_SELL*10000:.2f}‰ (最低 {COMMISSION_MIN} 元)")
    print(f"\n=== 指数覆盖 ===")
    for code, name in MAJOR_INDICES.items():
        print(f"  {code}: {name}")
