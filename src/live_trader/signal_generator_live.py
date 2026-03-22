"""
实时信号生成器

每日定时生成选股信号，用于实时交易执行
"""

import sys
from pathlib import Path
from datetime import datetime
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import CLEAN_METRICS_FILE
from logging_config import logger_instance as logger
from src.strategy.stock_selector import StockSelector


class LiveSignalGenerator:
    """实时信号生成器"""
    
    def __init__(self, metrics_file: Path):
        """
        初始化生成器
        
        Args:
            metrics_file: 股票指标文件（需定期更新）
        """
        self.metrics_file = metrics_file
        self.metrics_df = None
        self.load_metrics()
    
    def load_metrics(self):
        """加载最新指标数据"""
        try:
            self.metrics_df = pd.read_csv(self.metrics_file)
            logger.info(f"已加载 {len(self.metrics_df)} 只股票的指标")
        except Exception as e:
            logger.error(f"加载指标失败: {e}")
    
    def generate_today_signals(self) -> pd.DataFrame:
        """
        生成今日信号
        
        Returns:
            包含select_stocks和weights的DataFrame
        """
        if self.metrics_df is None or self.metrics_df.empty:
            logger.error("指标数据为空")
            return pd.DataFrame()
        
        # 按流通市值从小到大排序
        sorted_df = self.metrics_df.sort_values('float_market_cap')
        
        # 选取最小的3只股票
        selected = sorted_df.head(3)
        
        signals = pd.DataFrame({
            'symbol': selected['symbol'].values,
            'name': selected['name'].values,
            'float_market_cap': selected['float_market_cap'].values,
            'position_weight': [1/3, 1/3, 1/3],
            'generated_at': datetime.now(),
        })
        
        logger.info(f"生成了 {len(signals)} 个信号:")
        for _, row in signals.iterrows():
            logger.info(f"  {row['symbol']} {row['name']}: 权重={row['position_weight']:.2%}")
        
        return signals


def main():
    """主程序"""
    logger.info("=" * 60)
    logger.info("实时信号生成器")
    logger.info("=" * 60)
    
    generator = LiveSignalGenerator(Path(CLEAN_METRICS_FILE))
    
    signals = generator.generate_today_signals()
    
    if signals.empty:
        logger.error("信号生成失败")
        return False
    
    # 保存信号
    output_file = Path("signals") / f"{datetime.now().strftime('%Y%m%d')}_signals.csv"
    output_file.parent.mkdir(exist_ok=True)
    signals.to_csv(output_file, index=False)
    
    logger.info(f"✓ 信号已保存至: {output_file}")
    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
