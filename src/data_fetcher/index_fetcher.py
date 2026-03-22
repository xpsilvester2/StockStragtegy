"""
获取指数成分股

使用akshare库从10大主流A股指数获取成分股列表，并去重合并
"""

import sys
import time
from pathlib import Path
import pandas as pd
import akshare as ak

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import (
    MAJOR_INDICES,
    INDEX_CONSTITUENTS_FILE,
    DEBUG_MODE,
    SAMPLE_SIZE,
    AKSHARE_RATE_LIMIT
)
from logging_config import logger_instance as logger
from utils import save_csv, print_dataframe_info


def fetch_index_constituents(index_code: str, index_name: str) -> pd.DataFrame:
    """
    获取单个指数的成分股
    
    Args:
        index_code: 指数代码 (如 "000300")
        index_name: 指数名称
        
    Returns:
        成分股DataFrame，包含列: symbol, symbol_name, index_code, index_name
    """
    try:
        logger.info(f"正在获取 {index_name} ({index_code}) 的成分股...")
        
        # 使用 index_stock_cons_csindex 获取CSIndex指数成分
        df = ak.index_stock_cons_csindex(symbol=index_code)
        
        if df.empty:
            logger.warning(f"  {index_name}: 未获取到数据")
            return pd.DataFrame()
        
        # 重命名列以统一格式
        # 原列名: 日期, 指数代码, 指数名称, 成分券代码, 成分券名称, 交易所, 交易所英文名称
        df_processed = pd.DataFrame({
            'symbol': df['成分券代码'],
            'symbol_name': df['成分券名称'],
            'index_code': index_code,
            'index_name': index_name,
            'exchange': df.get('交易所', '')
        })
        
        logger.info(f"  {index_name}: 获取 {len(df_processed)} 只成分股")
        return df_processed
        
    except Exception as e:
        logger.error(f"获取 {index_name} ({index_code}) 失败: {e}")
        return pd.DataFrame()


def fetch_all_index_constituents() -> pd.DataFrame:
    """
    获取所有主要指数的成分股，并去重合并
    
    Returns:
        去重后的成分股DataFrame
    """
    all_constituents = []
    
    for idx, (index_code, index_name) in enumerate(MAJOR_INDICES.items(), 1):
        logger.info(f"\n[{idx}/{len(MAJOR_INDICES)}] 处理指数: {index_name}")
        
        df = fetch_index_constituents(index_code, index_name)
        if not df.empty:
            all_constituents.append(df)
        
        # 速率限制，避免被服务器限流
        if idx < len(MAJOR_INDICES):
            logger.debug(f"等待 {AKSHARE_RATE_LIMIT}s 避免速率限制...")
            time.sleep(AKSHARE_RATE_LIMIT)
    
    if not all_constituents:
        logger.error("未获取到任何成分股数据!")
        return pd.DataFrame()
    
    # 合并所有指数的成分股
    combined_df = pd.concat(all_constituents, ignore_index=True)
    
    # 按symbol去重，保留第一次出现的记录
    deduped_df = combined_df.drop_duplicates(subset=['symbol'], keep='first')
    
    logger.info(f"\n获取完成:")
    logger.info(f"  原始记录数: {len(combined_df)}")
    logger.info(f"  指数覆盖数: {len(MAJOR_INDICES)}")
    logger.info(f"  去重后股票数: {len(deduped_df)}")
    
    # 按symbol排序
    deduped_df = deduped_df.sort_values('symbol').reset_index(drop=True)
    
    return deduped_df


def main():
    """主程序"""
    logger.info("=" * 60)
    logger.info("开始获取A股指数成分股")
    logger.info("=" * 60)
    
    # 获取成分股
    constituents_df = fetch_all_index_constituents()
    
    if constituents_df.empty:
        logger.error("失败: 未获取到任何数据")
        return False
    
    # 打印信息
    print_dataframe_info(constituents_df, "指数成分股汇总")
    
    # 显示数据样本
    if len(constituents_df) > 0:
        logger.info("\n样本数据 (前5行):")
        for idx, row in constituents_df.head(5).iterrows():
            logger.info(f"  {row['symbol']}: {row['symbol_name']} (首次出现于 {row['index_name']})")
    
    # 保存到CSV
    if save_csv(constituents_df, INDEX_CONSTITUENTS_FILE):
        logger.info(f"✓ 成分股列表已保存至: {INDEX_CONSTITUENTS_FILE}")
        return True
    else:
        logger.error("✗ 保存成分股列表失败")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
