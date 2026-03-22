"""
回测执行器

加载数据，构建Cerebro引擎，运行回测，生成结果
"""

import sys
from pathlib import Path
from datetime import datetime
import pandas as pd
import numpy as np
import backtrader as bt

sys.path.insert(0, str(Path(__file__).parent))

from config import (
    CLEAN_OHLC_FILE,
    DAILY_SIGNALS_FILE,
    BACKTEST_START_DATE,
    BACKTEST_END_DATE,
    BACKTEST_START_DATE_DISPLAY,
    BACKTEST_END_DATE_DISPLAY,
    BACKTEST_REPORT_FILE,
    TRADE_LOG_FILE,
    COMMISSION_BUY,
    COMMISSION_SELL,
    COMMISSION_MIN,
)
from logging_config import logger_instance as logger
from strategy.backtrader_strategy import SmallCapStrategy
from utils import save_csv


class PandasData(bt.feeds.PandasData):
    """
    自定义Pandas数据源
    """
    params = (
        ('dtformat', '%Y-%m-%d'),
        ('datetime', 'date'),
        ('open', 'open'),
        ('high', 'high'),
        ('low', 'low'),
        ('close', 'close'),
        ('volume', 'volume'),
        ('openinterest', -1),
    )


class CommissionScheme(object):
    """
    佣金模式：按万分比计算，最低5元
    """
    
    def __init__(self, buy_rate=COMMISSION_BUY, sell_rate=COMMISSION_SELL, min_amount=COMMISSION_MIN):
        self.buy_rate = buy_rate
        self.sell_rate = sell_rate
        self.min_amount = min_amount
    
    def __call__(self, trade):
        """计算佣金"""
        if trade.isbuy():
            commission = trade.executed.value * self.buy_rate
        else:
            commission = trade.executed.value * self.sell_rate
        
        # 最低佣金
        commission = max(commission, self.min_amount)
        
        return commission


def prepare_data(ohlc_file: Path) -> dict:
    """
    准备回测所需的数据
    
    Args:
        ohlc_file: OHLC数据文件路径
        
    Returns:
        {symbol: DataFrame} 字典，每个symbol一个DataFrame
    """
    logger.info("准备回测数据...")
    
    # 加载OHLC数据
    df = pd.read_parquet(ohlc_file)
    
    # 过滤日期范围
    df['date'] = pd.to_datetime(df['date'])
    mask = (df['date'] >= BACKTEST_START_DATE_DISPLAY) & (df['date'] <= BACKTEST_END_DATE_DISPLAY)
    df = df[mask].copy()
    
    logger.info(f"日期范围: {df['date'].min().date()} 至 {df['date'].max().date()}")
    
    # 按symbol分组
    data_dict = {}
    symbols = df['symbol'].unique()
    
    for symbol in symbols:
        symbol_data = df[df['symbol'] == symbol][['date', 'open', 'high', 'low', 'close', 'volume']].copy()
        symbol_data = symbol_data.set_index('date').sort_index()
        
        if len(symbol_data) > 0:
            data_dict[symbol] = symbol_data
    
    logger.info(f"准备了 {len(data_dict)} 个symbol的数据")
    return data_dict


def run_backtest(data_dict: dict, signals_file: Path) -> bt.Cerebro:
    """
    运行回测
    
    Args:
        data_dict: {symbol: DataFrame} 数据字典
        signals_file: 选股信号文件路径
        
    Returns:
        运行后的Cerebro对象
    """
    logger.info("=" * 60)
    logger.info("初始化回测引擎")
    logger.info("=" * 60)
    
    # 创建Cerebro实例
    cerebro = bt.Cerebro()
    
    # 添加初始资金
    initial_cash = 1000000.0  # 100万元
    cerebro.broker.setcash(initial_cash)
    logger.info(f"初始资金: {initial_cash:,.0f}")
    
    # 设置佣金
    commission = CommissionScheme()
    cerebro.broker.addcash_fund(
        amount=initial_cash,
        cash_callback=None
    )
    # 自定义佣金计算
    class CustomCommission(bt.CommInfoBase):
        def _getcommission(self, size, price, pseudotrade):
            if pseudotrade.isbuy():
                rate = COMMISSION_BUY
            else:
                rate = COMMISSION_SELL
            commission = abs(size) * price * rate
            commission = max(commission, COMMISSION_MIN)
            return commission
    
    cerebro.broker.addcommissioninfo(CustomCommission())
    logger.info(f"佣金设置: 买{COMMISSION_BUY*10000:.2f}‰ / 卖{COMMISSION_SELL*10000:.2f}‰ (最低{COMMISSION_MIN}元)")
    
    # 添加数据源
    logger.info(f"\n添加数据源...")
    for symbol, data_df in data_dict.items():
        data = PandasData(dataname=data_df)
        cerebro.adddata(data, name=symbol)
    
    logger.info(f"已添加 {len(data_dict)} 个symbol的数据")
    
    # 添加策略
    logger.info(f"\n添加策略...")
    cerebro.addstrategy(SmallCapStrategy)
    
    # 添加分析器
    logger.info(f"添加分析器...")
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
    cerebro.addanalyzer(bt.analyzers.MaxDrawDown, _name='maxdrawdown')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    
    # 运行回测
    logger.info(f"\n" + "=" * 60)
    logger.info("开始运行回测")
    logger.info("=" * 60)
    
    results = cerebro.run()
    strat = results[0]
    
    # 加载信号到策略
    try:
        strat.load_signals(signals_file)
    except Exception as e:
        logger.error(f"加载信号失败: {e}")
        return None
    
    logger.info("✓ 回测完成")
    
    return strat, cerebro


def generate_report(strat, cerebro, initial_cash=1000000.0):
    """
    生成回测报告
    
    Args:
        strat: 策略对象
        cerebro: Cerebro对象
        initial_cash: 初始资金
    """
    logger.info(f"\n" + "=" * 60)
    logger.info("回测结果统计")
    logger.info("=" * 60)
    
    final_value = cerebro.broker.getvalue()
    total_return = (final_value - initial_cash) / initial_cash
    
    logger.info(f"\n账户资金变化:")
    logger.info(f"  初始资金: {initial_cash:,.0f} 元")
    logger.info(f"  最终资金: {final_value:,.0f} 元")
    logger.info(f"  总收益: {final_value - initial_cash:,.0f} 元")
    logger.info(f"  总收益率: {total_return*100:.2f}%")
    
    # 交易记录
    trades_log = strat.get_trades_log()
    logger.info(f"\n交易统计:")
    logger.info(f"  总交易次数: {len(trades_log)}")
    
    if len(trades_log) > 0:
        buy_count = sum(1 for t in trades_log if t['action'] == 'BUY')
        sell_count = sum(1 for t in trades_log if t['action'] == 'SELL')
        logger.info(f"  买入次数: {buy_count}")
        logger.info(f"  卖出次数: {sell_count}")
    
    # 生成报告文本
    report_lines = [
        "=" * 60,
        "A股小市值策略回测报告",
        "=" * 60,
        f"\n回测参数:",
        f"  回测周期: {BACKTEST_START_DATE_DISPLAY} ~ {BACKTEST_END_DATE_DISPLAY}",
        f"  初始资金: {initial_cash:,.0f} 元",
        f"  持仓数量: 3只股票（等权重）",
        f"  调仓周期: 5个交易日",
        f"\n费用设置:",
        f"  买入费率: {COMMISSION_BUY*10000:.2f}‰",
        f"  卖出费率: {COMMISSION_SELL*10000:.2f}‰",
        f"  最低费金: {COMMISSION_MIN}元",
        f"\n回测结果:",
        f"  最终资金: {final_value:,.0f} 元",
        f"  总收益: {final_value - initial_cash:,.0f} 元",
        f"  总收益率: {total_return*100:.2f}%",
        f"  交易次数: {len(trades_log)}",
        "",
        "=" * 60,
        "注：详细交易记录请参见 trade_log.csv",
        "=" * 60,
    ]
    
    report_text = "\n".join(report_lines)
    logger.info(report_text)
    
    # 保存报告
    try:
        with open(BACKTEST_REPORT_FILE, 'w', encoding='utf-8') as f:
            f.write(report_text)
        logger.info(f"\n✓ 报告已保存至: {BACKTEST_REPORT_FILE}")
    except Exception as e:
        logger.error(f"保存报告失败: {e}")
    
    # 保存交易记录
    if trades_log:
        trades_df = pd.DataFrame(trades_log)
        save_csv(trades_df, Path(TRADE_LOG_FILE))
    
    return {
        'initial_cash': initial_cash,
        'final_value': final_value,
        'total_return': total_return,
        'trades': len(trades_log),
    }


def main():
    """主程序"""
    logger.info("\n" + "=" * 60)
    logger.info("A股小市值策略回测")
    logger.info("=" * 60)
    
    # 检查输入文件
    if not Path(CLEAN_OHLC_FILE).exists():
        logger.error(f"OHLC数据不存在: {CLEAN_OHLC_FILE}")
        logger.info("请先运行: python -m src.data_preprocessor")
        return False
    
    if not Path(DAILY_SIGNALS_FILE).exists():
        logger.error(f"选股信号不存在: {DAILY_SIGNALS_FILE}")
        logger.info("请先运行: python -m src.strategy.stock_selector")
        return False
    
    # 准备数据
    data_dict = prepare_data(Path(CLEAN_OHLC_FILE))
    if not data_dict:
        logger.error("数据准备失败")
        return False
    
    # 运行回测
    result = run_backtest(data_dict, Path(DAILY_SIGNALS_FILE))
    if result is None:
        logger.error("回测执行失败")
        return False
    
    strat, cerebro = result
    
    # 生成报告
    stats = generate_report(strat, cerebro)
    
    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
