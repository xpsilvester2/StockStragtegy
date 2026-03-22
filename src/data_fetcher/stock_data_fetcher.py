"""
批量下载A股日线数据

从akshare获取指数成分股的日线OHLC数据，并保存为Parquet格式
"""

import sys
import time
from pathlib import Path
from typing import Optional, List, Dict
import pandas as pd
import akshare as ak

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import (
    BACKTEST_START_DATE,
    BACKTEST_END_DATE,
    INDEX_CONSTITUENTS_FILE,
    RAW_OHLC_FILE,
    DEBUG_MODE,
    SAMPLE_SIZE,
    AKSHARE_RATE_LIMIT
)
from logging_config import logger_instance as logger
from utils import load_csv, save_parquet, print_dataframe_info


def fetch_stock_daily_data(
    symbol: str,
    start_date: str = BACKTEST_START_DATE,
    end_date: str = BACKTEST_END_DATE
) -> Optional[pd.DataFrame]:
    """
    获取单只股票的日线数据
    
    Args:
        symbol: 股票代码 (如 "000001")
        start_date: 开始日期 (YYYYMMDD格式)
        end_date: 结束日期 (YYYYMMDD格式)
        
    Returns:
        日线数据DataFrame，包含列: symbol, date, open, high, low, close, volume, amount
        如果获取失败返回None
    """
    try:
        df = ak.stock_zh_a_hist(
            symbol=symbol,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust=""  # 不复权
        )
        
        if df.empty:
            logger.warning(f"  {symbol}: 无数据")
            return None
        
        # 重命名列为英文，便于下游处理
        # 原列: 日期, 开盘, 收盘, 最高, 最低, 成交量, 成交额, 振幅, 涨跌幅, 涨跌额, 换手率, 股票代码
        df_processed = pd.DataFrame({
            'symbol': symbol,
            'date': pd.to_datetime(df['日期']),
            'open': pd.to_numeric(df['开盘']),
            'high': pd.to_numeric(df['最高']),
            'low': pd.to_numeric(df['最低']),
            'close': pd.to_numeric(df['收盘']),
            'volume': pd.to_numeric(df['成交量'], errors='coerce'),
            'amount': pd.to_numeric(df['成交额'], errors='coerce'),
        })
        
        # 删除任何包含NaN的行（停牌或数据缺失）
        df_processed = df_processed.dropna()
        
        logger.debug(f"  {symbol}: 获取 {len(df_processed)} 条数据")
        return df_processed
        
    except Exception as e:
        logger.error(f"  {symbol}: 获取失败 - {e}")
        return None


def fetch_all_stock_data(constituent_file: Path) -> pd.DataFrame:
    """
    批量获取所有成分股的日线数据
    
    Args:
        constituent_file: 成分股列表文件路径
        
    Returns:
        合并后的日线数据DataFrame
    """
    # 加载成分股列表
    constituents_df = load_csv(constituent_file)
    if constituents_df is None or constituents_df.empty:
        logger.error(f"无法加载成分股列表: {constituent_file}")
        return pd.DataFrame()
    
    symbols = constituents_df['symbol'].tolist()
    
    # 如果DEBUG模式，只处理部分数据
    if DEBUG_MODE and SAMPLE_SIZE:
        symbols = symbols[:SAMPLE_SIZE]
        logger.info(f"DEBUG模式: 仅处理前 {SAMPLE_SIZE} 个股票")
    
    logger.info(f"开始获取 {len(symbols)} 只股票的日线数据...")
    logger.info(f"日期范围: {BACKTEST_START_DATE} 至 {BACKTEST_END_DATE}")
    
    all_data = []
    failed_symbols = []
    
    for idx, symbol in enumerate(symbols, 1):
        logger.info(f"[{idx}/{len(symbols)}] 处理股票: {symbol}")
        
        df = fetch_stock_daily_data(symbol)
        if df is not None and not df.empty:
            all_data.append(df)
        else:
            failed_symbols.append(symbol)
        
        # 速率限制
        if idx < len(symbols):
            time.sleep(AKSHARE_RATE_LIMIT)
    
    logger.info(f"\n日线数据获取完成:")
    logger.info(f"  成功: {len(all_data)} 只")
    logger.info(f"  失败: {len(failed_symbols)} 只")
    
    if failed_symbols and len(failed_symbols) <= 10:
        logger.info(f"  失败股票: {', '.join(failed_symbols)}")
    
    if not all_data:
        logger.error("未获取到任何数据!")
        return pd.DataFrame()
    
    # 合并所有股票数据
    combined_df = pd.concat(all_data, ignore_index=True)
    
    # 展示统计信息
    logger.info(f"\n数据统计:")
    logger.info(f"  总记录数: {len(combined_df)}")
    logger.info(f"  日期范围: {combined_df['date'].min()} 至 {combined_df['date'].max()}")
    logger.info(f"  股票数: {combined_df['symbol'].nunique()}")
    logger.info(f"  日期数: {combined_df['date'].nunique()}")
    
    # 排序
    combined_df = combined_df.sort_values(['date', 'symbol']).reset_index(drop=True)
    
    return combined_df


def main():
    """主程序"""
    logger.info("=" * 60)
    logger.info("开始批量获取A股日线数据")
    logger.info("=" * 60)
    
    # 检查成分股文件是否存在
    if not Path(INDEX_CONSTITUENTS_FILE).exists():
        logger.error(f"成分股列表不存在: {INDEX_CONSTITUENTS_FILE}")
        logger.info("请先运行: python -m src.data_fetcher.index_fetcher")
        return False
    
    # 获取日线数据
    ohlc_df = fetch_all_stock_data(Path(INDEX_CONSTITUENTS_FILE))
    
    if ohlc_df.empty:
        logger.error("失败: 未获取到任何数据")
        return False
    
    # 打印信息
    print_dataframe_info(ohlc_df, "日线数据汇总")
    
    # 显示数据样本
    if len(ohlc_df) > 0:
        logger.info("\n样本数据 (前3行):")
        for idx, row in ohlc_df.head(3).iterrows():
            logger.info(f"  {row['symbol']} {row['date'].date()}: "
                       f"O={row['open']:.2f} H={row['high']:.2f} "
                       f"L={row['low']:.2f} C={row['close']:.2f} V={row['volume']:.0f}")
    
    # 保存为Parquet
    if save_parquet(ohlc_df, Path(RAW_OHLC_FILE)):
        logger.info(f"✓ 日线数据已保存至: {RAW_OHLC_FILE}")
        return True
    else:
        logger.error("✗ 保存日线数据失败")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
