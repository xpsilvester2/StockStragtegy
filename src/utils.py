"""
工具函数
"""

import os
from datetime import datetime
from pathlib import Path
import pandas as pd
from typing import Optional, List

from logging_config import logger_instance as logger


def ensure_dir(path: Path) -> None:
    """确保目录存在"""
    path.mkdir(parents=True, exist_ok=True)
    logger.debug(f"目录已就绪: {path}")


def load_parquet(file_path: Path, **kwargs) -> Optional[pd.DataFrame]:
    """加载Parquet文件"""
    if not file_path.exists():
        logger.warning(f"文件不存在: {file_path}")
        return None
    try:
        df = pd.read_parquet(file_path, **kwargs)
        logger.info(f"已加载 {file_path.name}: {len(df)} 行, {len(df.columns)} 列")
        return df
    except Exception as e:
        logger.error(f"加载Parquet失败 {file_path}: {e}")
        return None


def save_parquet(df: pd.DataFrame, file_path: Path, **kwargs) -> bool:
    """保存Parquet文件"""
    try:
        ensure_dir(file_path.parent)
        df.to_parquet(file_path, **kwargs)
        logger.info(f"已保存 {file_path.name}: {len(df)} 行, {len(df.columns)} 列")
        return True
    except Exception as e:
        logger.error(f"保存Parquet失败 {file_path}: {e}")
        return False


def load_csv(file_path: Path, **kwargs) -> Optional[pd.DataFrame]:
    """加载CSV文件"""
    if not file_path.exists():
        logger.warning(f"文件不存在: {file_path}")
        return None
    try:
        df = pd.read_csv(file_path, **kwargs)
        logger.info(f"已加载 {file_path.name}: {len(df)} 行, {len(df.columns)} 列")
        return df
    except Exception as e:
        logger.error(f"加载CSV失败 {file_path}: {e}")
        return None


def save_csv(df: pd.DataFrame, file_path: Path, **kwargs) -> bool:
    """保存CSV文件"""
    try:
        ensure_dir(file_path.parent)
        df.to_csv(file_path, index=False, **kwargs)
        logger.info(f"已保存 {file_path.name}: {len(df)} 行, {len(df.columns)} 列")
        return True
    except Exception as e:
        logger.error(f"保存CSV失败 {file_path}: {e}")
        return False


def date_to_akshare_format(date: str) -> str:
    """将日期转换为akshare格式 (YYYYMMDD)
    
    输入格式支持: YYYY-MM-DD, YYYYMMDD
    输出格式: YYYYMMDD
    """
    if "-" in date:
        return date.replace("-", "")
    return date


def date_from_akshare_format(date_str: str) -> str:
    """将akshare格式日期转换为标准格式
    
    输入格式: YYYYMMDD
    输出格式: YYYY-MM-DD
    """
    if len(date_str) == 8:
        return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
    return date_str


def print_dataframe_info(df: pd.DataFrame, name: str = "DataFrame") -> None:
    """打印DataFrame信息"""
    if df is None or df.empty:
        logger.warning(f"{name} 为空或None")
        return
    
    logger.info(f"=== {name} 信息 ===")
    logger.info(f"形状: {df.shape}")
    logger.info(f"列: {list(df.columns)}")
    if len(df) > 0:
        logger.info(f"首行:\n{df.iloc[0].to_dict()}")
        logger.info(f"最后一行:\n{df.iloc[-1].to_dict()}")
