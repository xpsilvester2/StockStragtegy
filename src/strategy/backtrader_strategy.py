"""
Backtrader 策略实现

基于每日选股信号的小市值策略
"""

import sys
from pathlib import Path
import pandas as pd
import backtrader as bt

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import (
    CLEAN_OHLC_FILE,
    DAILY_SIGNALS_FILE,
    NUM_STOCKS,
    REBALANCE_PERIOD_DAYS,
    COMMISSION_BUY,
    COMMISSION_SELL,
    COMMISSION_MIN,
)
from logging_config import logger_instance as logger


class SmallCapStrategy(bt.Strategy):
    """
    小市值策略
    
    策略特征：
    - 每个交易日检查是否需要调仓
    - 按预设信号选择目标持仓
    - 卖出不在目标中的股票，买入新目标股票
    - 等权重分配
    """
    
    params = (
        ('rebalance_period', REBALANCE_PERIOD_DAYS),
    )
    
    def __init__(self):
        """初始化策略"""
        self.signals_df = {}  # 日期 -> 信号字典
        self.current_holdings = set()  # 当前持仓集合
        self.bar_counter = 0
        self.last_rebalance_bar = 0
        self.trades_log = []  # 交易记录
        
        logger.info("SmallCapStrategy 已初始化")
    
    def load_signals(self, signals_file: Path):
        """
        加载选股信号
        
        Args:
            signals_file: 信号CSV文件路径
        """
        try:
            df = pd.read_csv(signals_file)
            df['date'] = pd.to_datetime(df['date']).dt.date
            
            # 转换为日期 -> [symbol列表] 的字典
            self.signals_df = {
                date: group['symbol'].tolist()
                for date, group in df.groupby('date')
            }
            
            logger.info(f"已加载 {len(self.signals_df)} 个交易日的信号")
            
        except Exception as e:
            logger.error(f"加载信号失败: {e}")
            raise
    
    def prenext(self):
        """处理历史数据（warm-up），不执行策略逻辑"""
        self.bar_counter += 1
    
    def next(self):
        """策略主逻辑，每个bar执行一次（每个交易日）"""
        self.bar_counter += 1
        current_date = self.data.datetime.date(0)
        
        # 检查是否需要调仕
        bars_since_rebalance = self.bar_counter - self.last_rebalance_bar
        
        if bars_since_rebalance >= self.params.rebalance_period:
            self.rebalance(current_date)
            self.last_rebalance_bar = self.bar_counter
    
    def rebalance(self, current_date):
        """
        调仓逻辑
        
        Args:
            current_date: 当前交易日期
        """
        # 获取今日的目标持仓
        target_symbols = self.signals_df.get(current_date, [])
        target_set = set(target_symbols)
        
        if not target_symbols:
            logger.debug(f"{current_date}: 无信号，保持当前持仓")
            return
        
        # 卖出不在目标中的持仓
        to_sell = self.current_holdings - target_set
        for symbol in to_sell:
            data = self.datasbyname.get(symbol)
            if data and len(self) > 0:  # 只有有数据且有持仓时才卖出
                size = self.getposition(data).size
                if size > 0:
                    order = self.sell(data=data, size=size)
                    self.trades_log.append({
                        'date': current_date,
                        'action': 'SELL',
                        'symbol': symbol,
                        'price': data.close[0],
                        'size': size,
                    })
                    logger.debug(f"{current_date}: 卖出 {symbol} {size} 手")
        
        # 买入目标持仓
        to_buy = target_set - self.current_holdings
        
        # 计算每只股票的目标投资金额
        portfolio_value = self.broker.getvalue()
        target_value_per_stock = portfolio_value / NUM_STOCKS
        
        for symbol in to_buy:
            data = self.datasbyname.get(symbol)
            if data and target_value_per_stock > 0:
                # 计算应该买入的手数
                stake = target_value_per_stock / 100  # 100股为一手
                
                if stake > 0:
                    order = self.buy(data=data, size=int(stake))
                    self.trades_log.append({
                        'date': current_date,
                        'action': 'BUY',
                        'symbol': symbol,
                        'price': data.close[0],
                        'size': int(stake),
                    })
                    logger.debug(f"{current_date}: 买入 {symbol} {int(stake)} 手")
        
        # 更新当前持仓
        self.current_holdings = target_set
    
    def notify_order(self, order):
        """订单反馈"""
        if order.status in [order.Submitted, order.Accepted]:
            return
        
        if order.status in [order.Completed]:
            if order.isbuy():
                logger.debug(f"购买执行: {order.executed.price:.2f}, 数量: {order.executed.size}")
            elif order.issell():
                logger.debug(f"售出执行: {order.executed.price:.2f}, 数量: {order.executed.size}")
        
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            logger.warning(f"订单被拒: {order.status}")
    
    def get_trades_log(self):
        """获取交易记录"""
        return self.trades_log


def create_strategy():
    """创建策略类"""
    return SmallCapStrategy


if __name__ == "__main__":
    logger.info("SmallCapStrategy 模块已加载")
