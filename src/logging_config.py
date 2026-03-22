"""
日志配置
"""

import sys
from pathlib import Path
from loguru import logger

from config import LOG_LEVEL, LOG_FORMAT, get_log_file


def setup_logging():
    """初始化日志系统"""
    
    # 移除默认处理器
    logger.remove()
    
    # 添加控制台输出
    logger.add(
        sys.stdout,
        level=LOG_LEVEL,
        format=LOG_FORMAT,
        colorize=True
    )
    
    # 添加文件输出
    log_file = get_log_file()
    logger.add(
        log_file,
        level=LOG_LEVEL,
        format=LOG_FORMAT,
        rotation="500 MB",
        retention="7 days"
    )
    
    logger.info(f"日志已初始化，输出文件: {log_file}")
    return logger


# 初始化日志
logger_instance = setup_logging()
