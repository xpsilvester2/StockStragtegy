"""
选股器 - 基于流通市值因子的选股逻辑

每个交易日，选择指数成分股中流通市值最小的3只股票，配置等权重
"""

import sys
from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))

from config import (
    CLEAN_OHLC_FILE,
    CLEAN_METRICS_FILE,
    DAILY_SIGNALS_FILE,
    NUM_STOCKS,
    POSITION_WEIGHT,
)
from logging_config import logger_instance as logger
from utils import load_parquet, load_csv, save_csv, print_dataframe_info


class StockSelector:
    """
    基于流通市值的选股器
    
    策略：每个交易日，选择流通市值最小的NUM_STOCKS只股票，等权重配置
    """
    
    def __init__(self, ohlc_file: Path, metrics_file: Path):
        """
        初始化选股器
        
        Args:
            ohlc_file: 清洁OHLC数据文件
            metrics_file: 股票指标文件
        """
        self.ohlc_df = load_parquet(ohlc_file)
        self.metrics_df = load_csv(metrics_file)
        
        if self.ohlc_df is None or self.ohlc_df.empty:
            raise ValueError(f"无法加载OHLC数据: {ohlc_file}")
        
        if self.metrics_df is None or self.metrics_df.empty:
            raise ValueError(f"无法加载指标数据: {metrics_file}")
        
        logger.info(f"选股器已初始化: {len(self.metrics_df)} 只股票")
    
    def select_stocks_for_date(self, date: pd.Timestamp) -> pd.DataFrame:
        """
        为指定日期选择目标股票
        
        选择逻辑：
        1. 筛选该日期有交易数据的股票
        2. 按流通市值从小到大排序
        3. 选取最小的NUM_STOCKS只
        4. 分配等权重
        
        Args:
            date: 交易日期 (pd.Timestamp)
            
        Returns:
            信号DataFrame，包含列: [date, symbol, position_weight]
            如果该日期无有效股票，返回空DataFrame
        """
        # 获取该日期有交易的股票
        day_data = self.ohlc_df[self.ohlc_df['date'] == date]
        
        if day_data.empty:
            return pd.DataFrame()
        
        day_symbols = day_data['symbol'].unique()
        
        # 获取这些股票的指标
        day_metrics = self.metrics_df[
            self.metrics_df['symbol'].isin(day_symbols)
        ].copy()
        
        if len(day_metrics) == 0:
            return pd.DataFrame()
        
        # 按流通市值从小到大排序
        day_metrics = day_metrics.sort_values('float_market_cap')
        
        # 选择最小的NUM_STOCKS只
        selected = day_metrics.head(NUM_STOCKS)
        
        # 建立信号
        signal = pd.DataFrame({
            'date': date,
            'symbol': selected['symbol'].values,
            'position_weight': POSITION_WEIGHT,
        })
        
        return signal
    
    def generate_signals(self) -> pd.DataFrame:
        """
        为所有交易日生成选股信号
        
        Returns:
            包含所有交易日信号的DataFrame
        """
        logger.info(f"开始生成选股信号...")
        
        # 获取所有唯一交易日
        trading_dates = sorted(self.ohlc_df['date'].unique())
        logger.info(f"交易日总数: {len(trading_dates)}")
        
        all_signals = []
        
        for idx, date in enumerate(trading_dates):
            if (idx + 1) % 100 == 0:
                logger.debug(f"已处理 {idx + 1}/{len(trading_dates)} 个交易日")
            
            signal = self.select_stocks_for_date(date)
            
            if not signal.empty:
                all_signals.append(signal)
        
        if not all_signals:
            logger.error("未生成任何信号")
            return pd.DataFrame()
        
        # 合并所有信号
        signals_df = pd.concat(all_signals, ignore_index=True)
        
        logger.info(f"信号生成完成: {len(signals_df)} 条记录")
        logger.info(f"覆盖日期: {signals_df['date'].min()} 至 {signals_df['date'].max()}")
        
        return signals_df
    
    def validate_signals(self, signals_df: pd.DataFrame) -> bool:
        """
        验证信号质量
        
        检查：
        - 每个日期恰好NUM_STOCKS条记录
        - 权重和为1.0（允许浮点数衍射）
        
        Args:
            signals_df: 信号DataFrame
            
        Returns:
            是否通过验证
        """
        if signals_df.empty:
            logger.error("信号为空")
            return False
        
        logger.info(f"验证信号质量...")
        
        # 检查每日记录数
        daily_counts = signals_df.groupby('date').size()
        
        if not (daily_counts == NUM_STOCKS).all():
            mismatched = daily_counts[daily_counts != NUM_STOCKS]
            logger.error(f"有 {len(mismatched)} 个日期的记录数不等于 {NUM_STOCKS}")
            logger.error(f"样本: {mismatched.head()}")
            return False
        
        # 检查权重和
        daily_weights = signals_df.groupby('date')['position_weight'].sum()
        
        tolerance = 1e-6
        if not ((daily_weights - 1.0).abs() < tolerance).all():
            mismatched_weights = daily_weights[(daily_weights - 1.0).abs() >= tolerance]
            logger.error(f"有 {len(mismatched_weights)} 个日期的权重和不等于1.0")
            logger.error(f"样本:\n{mismatched_weights.head()}")
            return False
        
        logger.info("✓ 信号质量验证通过")
        return True


def main():
    """主程序"""
    logger.info("=" * 60)
    logger.info("开始生成选股信号")
    logger.info("=" * 60)
    
    # 检查输入文件
    if not Path(CLEAN_OHLC_FILE).exists():
        logger.error(f"清洁OHLC数据不存在: {CLEAN_OHLC_FILE}")
        logger.info("请先运行: python -m src.data_preprocessor")
        return False
    
    if not Path(CLEAN_METRICS_FILE).exists():
        logger.error(f"清洁指标数据不存在: {CLEAN_METRICS_FILE}")
        logger.info("请先运行: python -m src.data_preprocessor")
        return False
    
    # 初始化选股器
    try:
        selector = StockSelector(
            Path(CLEAN_OHLC_FILE),
            Path(CLEAN_METRICS_FILE)
        )
    except ValueError as e:
        logger.error(f"初始化选股器失败: {e}")
        return False
    
    # 生成信号
    signals_df = selector.generate_signals()
    
    if signals_df.empty:
        logger.error("信号生成失败")
        return False
    
    # 验证信号
    if not selector.validate_signals(signals_df):
        logger.warning("信号验证失败，但继续保存")
    
    # 打印信息
    print_dataframe_info(signals_df, "选股信号汇总")
    
    # 显示样本
    logger.info("\n样本信号 (第一个交易日):")
    first_date = signals_df['date'].min()
    first_day_signals = signals_df[signals_df['date'] == first_date]
    for idx, row in first_day_signals.iterrows():
        logger.info(f"  {row['symbol']}: 权重={row['position_weight']:.4f}")
    
    logger.info("\n样本信号 (最后一个交易日):")
    last_date = signals_df['date'].max()
    last_day_signals = signals_df[signals_df['date'] == last_date]
    for idx, row in last_day_signals.iterrows():
        logger.info(f"  {row['symbol']}: 权重={row['position_weight']:.4f}")
    
    # 统计信息
    logger.info(f"\n信号统计:")
    logger.info(f"  总信号数: {len(signals_df)}")
    logger.info(f"  交易日数: {signals_df['date'].nunique()}")
    logger.info(f"  覆盖股票: {signals_df['symbol'].nunique()}")
    logger.info(f"  平均每日选股: {len(signals_df) / signals_df['date'].nunique():.1f}")
    
    # 保存信号
    if save_csv(signals_df, Path(DAILY_SIGNALS_FILE)):
        logger.info(f"✓ 选股信号已保存至: {DAILY_SIGNALS_FILE}")
        return True
    else:
        logger.error("✗ 保存选股信号失败")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
