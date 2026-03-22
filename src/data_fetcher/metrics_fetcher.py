"""
获取股票指标数据

从akshare获取股票的关键指标：流通市值、市盈率、上市天数等
"""

import sys
import time
from pathlib import Path
from datetime import datetime
import pandas as pd
import akshare as ak

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import (
    INDEX_CONSTITUENTS_FILE,
    STOCK_METRICS_FILE,
    AKSHARE_RATE_LIMIT,
    DEBUG_MODE,
    SAMPLE_SIZE
)
from logging_config import logger_instance as logger
from utils import load_csv, save_csv, print_dataframe_info


def fetch_stock_metrics_em() -> pd.DataFrame:
    """
    从东方财富获取所有A股实时行情和关键指标
    
    Returns:
        包含 symbol, float_market_cap, pe_ttm, 等字段的DataFrame
    """
    try:
        logger.info("正在从东方财富获取股票实时指标数据...")
        
        df = ak.stock_zh_a_spot_em()  # 获取A股实时行情
        
        if df.empty:
            logger.warning("未获取到东方财富数据")
            return pd.DataFrame()
        
        # 提取需要的列
        # 原列: 代码, 名称, 最新价, 涨跌幅, 涨跌额, 成交量, 成交额, 总市值, 流通市值, 市盈率-动态, 市净率, ...
        df_metrics = pd.DataFrame({
            'symbol': df['代码'],
            'name': df['名称'],
            'price': pd.to_numeric(df['最新价'], errors='coerce'),
            'float_market_cap': pd.to_numeric(df['流通市值'], errors='coerce'),  # 流通市值（元）
            'total_market_cap': pd.to_numeric(df['总市值'], errors='coerce'),
            'pe_ttm': pd.to_numeric(df['市盈率-动态'], errors='coerce'),
            'pb_ratio': pd.to_numeric(df['市净率'], errors='coerce'),
        })
        
        logger.info(f"获取到 {len(df_metrics)} 只股票的指标数据")
        return df_metrics
        
    except Exception as e:
        logger.error(f"获取股票指标失败: {e}")
        return pd.DataFrame()


def fetch_stock_ipo_info() -> pd.DataFrame:
    """
    获取股票IPO信息以计算上市天数
    
    Returns:
        包含 symbol, ipo_date, listing_days 的DataFrame
    """
    try:
        logger.info("正在获取股票IPO信息...")
        
        df = ak.stock_ipo_info()
        
        if df.empty:
            logger.warning("未获取到IPO信息")
            return pd.DataFrame()
        
        # 重命名列
        # 原列: 股票代码, 股票简称, 发行方式, 发行价格, 发行费率, 发行总数, 网上中签号, 
        #      网下配售价格, 网下配售数量, 网上发行数量, 网上申购上限, 上市日期, 登记日期, 上市推荐人, A股代码
        
        # 提取必要信息
        df_ipo = pd.DataFrame({
            'symbol': df['A股代码'],
            'ipo_date': pd.to_datetime(df['上市日期'], errors='coerce'),
        })
        
        # 计算上市天数（以2024-12-31为基准）
        reference_date = pd.to_datetime('2024-12-31')
        df_ipo['listing_days'] = (reference_date - df_ipo['ipo_date']).dt.days
        
        # 过滤有效数据
        df_ipo = df_ipo.dropna(subset=['symbol', 'ipo_date'])
        
        logger.info(f"获取到 {len(df_ipo)} 只股票的IPO信息")
        return df_ipo
        
    except Exception as e:
        logger.error(f"获取IPO信息失败: {e}")
        return pd.DataFrame()


def fetch_suspension_status() -> pd.DataFrame:
    """
    获取最近的停复牌信息
    
    Returns:
        包含 symbol, suspended 标志的DataFrame
    """
    try:
        logger.info("正在获取停复牌信息...")
        
        # 获取最近的停复牌数据
        # 这需要实时查询，因此使用一个相对较近的日期
        today = datetime.now().strftime("%Y%m%d")
        
        # akshare 的 stock_tfp_em() 可获取停复牌信息
        # 但这个接口可能返回较少数据，我们用备选方案：通过比对available列
        
        logger.info("停复牌信息需要通过实时行情推导")
        return pd.DataFrame()
        
    except Exception as e:
        logger.error(f"获取停复牌信息失败: {e}")
        return pd.DataFrame()


def merge_metrics(constituents_file: Path) -> pd.DataFrame:
    """
    合并成分股列表和指标数据
    
    Args:
        constituents_file: 成分股列表文件
        
    Returns:
        合并后的指标DataFrame
    """
    # 加载成分股列表
    constituents_df = load_csv(constituents_file)
    if constituents_df is None or constituents_df.empty:
        logger.error(f"无法加载成分股列表: {constituents_file}")
        return pd.DataFrame()
    
    symbols = constituents_df['symbol'].tolist()
    
    # 如果DEBUG模式，只处理部分数据
    if DEBUG_MODE and SAMPLE_SIZE:
        symbols = symbols[:SAMPLE_SIZE]
        logger.info(f"DEBUG模式: 仅处理前 {SAMPLE_SIZE} 个股票")
    
    # 获取实时指标
    metrics_df = fetch_stock_metrics_em()
    if metrics_df.empty:
        logger.error("未获取到指标数据")
        return pd.DataFrame()
    
    # 过滤为成分股范围
    metrics_df = metrics_df[metrics_df['symbol'].isin(symbols)].copy()
    
    # 获取IPO信息
    ipo_df = fetch_stock_ipo_info()
    
    if not ipo_df.empty:
        metrics_df = metrics_df.merge(ipo_df, on='symbol', how='left')
    else:
        metrics_df['ipo_date'] = None
        metrics_df['listing_days'] = None
    
    # 填充缺失的listing_days为大值（等同于满足>365天的条件）
    metrics_df['listing_days'] = metrics_df['listing_days'].fillna(999)
    
    logger.info(f"指标数据统计:")
    logger.info(f"  成分股数: {len(constituents_df)}")
    logger.info(f"  指标覆盖数: {len(metrics_df)}")
    logger.info(f"  缺失指标数: {len(constituents_df) - len(metrics_df)}")
    
    # 排序
    metrics_df = metrics_df.sort_values('symbol').reset_index(drop=True)
    
    return metrics_df


def main():
    """主程序"""
    logger.info("=" * 60)
    logger.info("开始获取股票指标数据")
    logger.info("=" * 60)
    
    # 检查成分股文件是否存在
    if not Path(INDEX_CONSTITUENTS_FILE).exists():
        logger.error(f"成分股列表不存在: {INDEX_CONSTITUENTS_FILE}")
        logger.info("请先运行: python -m src.data_fetcher.index_fetcher")
        return False
    
    # 合并指标数据
    metrics_df = merge_metrics(Path(INDEX_CONSTITUENTS_FILE))
    
    if metrics_df.empty:
        logger.error("失败: 未获取到任何指标数据")
        return False
    
    # 打印信息
    print_dataframe_info(metrics_df, "股票指标汇总")
    
    # 展示统计信息
    logger.info("\n指标统计:")
    logger.info(f"  流通市值范围: {metrics_df['float_market_cap'].min():.0f} 至 {metrics_df['float_market_cap'].max():.0f}")
    logger.info(f"  PE TTM范围: {metrics_df['pe_ttm'].min():.2f} 至 {metrics_df['pe_ttm'].max():.2f}")
    logger.info(f"  上市天数范围: {metrics_df['listing_days'].min():.0f} 至 {metrics_df['listing_days'].max():.0f}")
    
    # 显示数据样本
    if len(metrics_df) > 0:
        logger.info("\n样本数据 (前5个浮动市值最小的股票):")
        sample = metrics_df.nsmallest(5, 'float_market_cap')
        for idx, row in sample.iterrows():
            logger.info(f"  {row['symbol']} {row['name']}: "
                       f"float_cap={row['float_market_cap']/1e8:.2f}亿 "
                       f"PE={row['pe_ttm']:.2f} "
                       f"listing_days={row['listing_days']:.0f}")
    
    # 保存CSV
    if save_csv(metrics_df, Path(STOCK_METRICS_FILE)):
        logger.info(f"✓ 指标数据已保存至: {STOCK_METRICS_FILE}")
        return True
    else:
        logger.error("✗ 保存指标数据失败")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
