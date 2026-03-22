"""
数据预处理与清洗

合并OHLC数据和指标数据，应用过滤条件，生成清洁数据集
"""

import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))

from config import (
    RAW_OHLC_FILE,
    STOCK_METRICS_FILE,
    CLEAN_OHLC_FILE,
    CLEAN_METRICS_FILE,
    MIN_LISTING_DAYS,
    MIN_PE_TTM,
)
from logging_config import logger_instance as logger
from utils import load_parquet, load_csv, save_parquet, save_csv, print_dataframe_info


def filter_metrics(metrics_df: pd.DataFrame) -> pd.DataFrame:
    """
    应用过滤条件到指标数据
    
    过滤条件：
    - listing_days > MIN_LISTING_DAYS (365天)
    - pe_ttm > MIN_PE_TTM (0)
    - float_market_cap > 0 和有效数据
    
    Args:
        metrics_df: 未过滤的指标DataFrame
        
    Returns:
        过滤后的DataFrame
    """
    logger.info(f"应用过滤条件到指标数据...")
    original_count = len(metrics_df)
    
    # 过滤条件1: 上市时间 > 365天
    before_listing = len(metrics_df)
    metrics_df = metrics_df[metrics_df['listing_days'] >= MIN_LISTING_DAYS]
    logger.info(f"  上市时间 >= {MIN_LISTING_DAYS}天: {before_listing} → {len(metrics_df)}")
    
    # 过滤条件2: 市盈率 > 0
    before_pe = len(metrics_df)
    metrics_df = metrics_df[metrics_df['pe_ttm'] > MIN_PE_TTM]
    logger.info(f"  PE TTM > {MIN_PE_TTM}: {before_pe} → {len(metrics_df)}")
    
    # 过滤条件3: 流通市值有效
    before_cap = len(metrics_df)
    metrics_df = metrics_df[metrics_df['float_market_cap'] > 0]
    logger.info(f"  流通市值 > 0: {before_cap} → {len(metrics_df)}")
    
    logger.info(f"过滤结果: {original_count} → {len(metrics_df)} 只股票")
    return metrics_df


def filter_ohlc(ohlc_df: pd.DataFrame, valid_symbols: list) -> pd.DataFrame:
    """
    过滤OHLC数据，只保留有效股票的数据
    
    Args:
        ohlc_df: 原始OHLC DataFrame
        valid_symbols: 有效股票代码列表
        
    Returns:
        过滤后的DataFrame
    """
    logger.info(f"过滤OHLC数据...")
    original_count = len(ohlc_df)
    
    ohlc_df = ohlc_df[ohlc_df['symbol'].isin(valid_symbols)].copy()
    
    # 检查并移除任何包含NaN的行
    before_nan = len(ohlc_df)
    ohlc_df = ohlc_df.dropna(subset=['open', 'high', 'low', 'close', 'volume'])
    logger.info(f"  移除NaN行: {before_nan} → {len(ohlc_df)}")
    
    logger.info(f"过滤结果: {original_count} → {len(ohlc_df)} 条记录")
    return ohlc_df


def merge_and_clean() -> tuple:
    """
    合并OHLC和指标数据，进行清洁处理
    
    Returns:
        (cleaned_ohlc_df, cleaned_metrics_df)
    """
    logger.info("=" * 60)
    logger.info("开始数据合并与清洁")
    logger.info("=" * 60)
    
    # 1. 加载数据
    logger.info("\n[1/4] 加载数据...")
    ohlc_df = load_parquet(Path(RAW_OHLC_FILE))
    metrics_df = load_csv(Path(STOCK_METRICS_FILE))
    
    if ohlc_df is None or ohlc_df.empty:
        logger.error("无法加载OHLC数据")
        return None, None
    
    if metrics_df is None or metrics_df.empty:
        logger.error("无法加载指标数据")
        return None, None
    
    logger.info(f"  OHLC数据: {len(ohlc_df)} 条记录")
    logger.info(f"  指标数据: {len(metrics_df)} 条记录")
    
    # 2. 过滤指标数据
    logger.info("\n[2/4] 过滤指标数据...")
    metrics_df = filter_metrics(metrics_df)
    
    valid_symbols = metrics_df['symbol'].tolist()
    logger.info(f"  有效股票数: {len(valid_symbols)}")
    
    # 3. 过滤OHLC数据
    logger.info("\n[3/4] 过滤OHLC数据...")
    ohlc_df = filter_ohlc(ohlc_df, valid_symbols)
    
    # 4. 数据质量检查
    logger.info("\n[4/4] 数据质量检查...")
    
    # 检查价格逻辑
    price_invalid = ohlc_df[
        (ohlc_df['high'] < ohlc_df['low']) |
        (ohlc_df['high'] < ohlc_df['open']) |
        (ohlc_df['high'] < ohlc_df['close']) |
        (ohlc_df['low'] > ohlc_df['open']) |
        (ohlc_df['low'] > ohlc_df['close'])
    ]
    if len(price_invalid) > 0:
        logger.warning(f"  发现 {len(price_invalid)} 条异常价格数据，已移除")
        ohlc_df = ohlc_df[~ohlc_df.index.isin(price_invalid.index)]
    
    # 再次过滤指标数据，移除OHLC中不存在的股票
    symbols_in_ohlc = ohlc_df['symbol'].unique()
    metrics_df = metrics_df[metrics_df['symbol'].isin(symbols_in_ohlc)].copy()
    
    logger.info(f"\n清洁后数据统计:")
    logger.info(f"  OHLC记录: {len(ohlc_df)}")
    logger.info(f"  指标记录: {len(metrics_df)}")
    logger.info(f"  有效股票: {ohlc_df['symbol'].nunique()}")
    logger.info(f"  日期范围: {ohlc_df['date'].min()} 至 {ohlc_df['date'].max()}")
    
    return ohlc_df, metrics_df


def main():
    """主程序"""
    logger.info("数据预处理与清洁")
    logger.info("=" * 60)
    
    # 检查源数据是否存在
    if not Path(RAW_OHLC_FILE).exists():
        logger.error(f"原始OHLC数据不存在: {RAW_OHLC_FILE}")
        logger.info("请先运行: python -m src.data_fetcher.stock_data_fetcher")
        return False
    
    if not Path(STOCK_METRICS_FILE).exists():
        logger.error(f"指标数据不存在: {STOCK_METRICS_FILE}")
        logger.info("请先运行: python -m src.data_fetcher.metrics_fetcher")
        return False
    
    # 合并和清洁
    ohlc_df, metrics_df = merge_and_clean()
    
    if ohlc_df is None or metrics_df is None:
        logger.error("数据合并失败")
        return False
    
    if ohlc_df.empty or metrics_df.empty:
        logger.error("清洁后数据为空")
        return False
    
    # 打印信息
    logger.info("\n=== 清洁后OHLC数据 ===")
    print_dataframe_info(ohlc_df, "OHLC")
    
    logger.info("\n=== 清洁后指标数据 ===")
    print_dataframe_info(metrics_df, "Metrics")
    
    # 显示样本
    logger.info("\n样本OHLC数据 (前3行):")
    for idx, row in ohlc_df.head(3).iterrows():
        logger.info(f"  {row['symbol']} {row['date'].date()}: "
                   f"OHLC={row['open']:.2f}/{row['high']:.2f}/{row['low']:.2f}/{row['close']:.2f}")
    
    logger.info("\n样本指标数据 (流通市值最小的3只):")
    sample = metrics_df.nsmallest(3, 'float_market_cap')
    for idx, row in sample.iterrows():
        logger.info(f"  {row['symbol']} {row['name']}: "
                   f"float_cap={row['float_market_cap']/1e8:.2f}亿 "
                   f"PE={row['pe_ttm']:.2f}")
    
    # 保存清洁数据
    logger.info("\n保存清洁数据...")
    success_ohlc = save_parquet(ohlc_df, Path(CLEAN_OHLC_FILE))
    success_metrics = save_csv(metrics_df, Path(CLEAN_METRICS_FILE))
    
    if success_ohlc and success_metrics:
        logger.info("✓ 清洁数据已保存:")
        logger.info(f"  {CLEAN_OHLC_FILE}")
        logger.info(f"  {CLEAN_METRICS_FILE}")
        return True
    else:
        logger.error("✗ 保存清洁数据失败")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
