"""
回测结果分析与可视化

生成权益曲线图、月度收益热力图等分析图表
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib import rcParams
import seaborn as sns

sys.path.insert(0, str(Path(__file__).parent))

from config import (
    CLEAN_OHLC_FILE,
    TRADE_LOG_FILE,
    EQUITY_CURVE_FILE,
    RETURNS_HEATMAP_FILE,
    DRAWDOWN_FILE,
)
from logging_config import logger_instance as logger
from utils import load_parquet, load_csv


# 设置中文字体
rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
rcParams['axes.unicode_minus'] = False


def calculate_equity_curve(ohlc_df: pd.DataFrame, trade_log_df: pd.DataFrame) -> pd.DataFrame:
    """
    计算权益曲线
    
    简化版本：基于初始资金和每日持仓估值
    
    Args:
        ohlc_df: OHLC数据
        trade_log_df: 交易记录
        
    Returns:
        包含日期和权益值的DataFrame
    """
    logger.info("计算权益曲线...")
    
    initial_capital = 1000000.0  # 初始100万
    
    # 获取所有唯一日期
    dates = sorted(ohlc_df['date'].unique())
    
    equity_curve = []
    current_positions = {}  # {symbol: quantity}
    cash = initial_capital  # 现金余额
    
    for date in dates:
        # 处理该日期的交易（买卖）
        day_trades = trade_log_df[trade_log_df['date'] == date] if not trade_log_df.empty else pd.DataFrame()
        
        for _, trade in day_trades.iterrows():
            symbol = trade['symbol']
            action = trade['action']
            quantity = trade['size']
            price = trade['price']
            
            if action == 'BUY':
                cost = quantity * price * 100  # quantity是手数，1手=100股
                cash -= cost
                current_positions[symbol] = current_positions.get(symbol, 0) + quantity * 100
            elif action == 'SELL':
                revenue = quantity * price * 100
                cash += revenue
                current_positions[symbol] = current_positions.get(symbol, 0) - quantity * 100
        
        # 计算该日期的持仓市值
        day_ohlc = ohlc_df[ohlc_df['date'] == date]
        position_value = 0
        
        for symbol, quantity in current_positions.items():
            symbol_price = day_ohlc[day_ohlc['symbol'] == symbol]['close']
            if not symbol_price.empty:
                position_value += symbol_price.iloc[0] * quantity
        
        # 总权益 = 现金 + 持仓市值
        total_equity = cash + position_value
        
        equity_curve.append({
            'date': date,
            'equity': total_equity,
            'cash': cash,
            'position_value': position_value,
        })
    
    equity_df = pd.DataFrame(equity_curve)
    logger.info(f"权益曲线计算完成: {len(equity_df)} 个交易日")
    
    return equity_df


def plot_equity_curve(equity_df: pd.DataFrame, output_file: Path):
    """
    绘制权益曲线图
    
    Args:
        equity_df: 权益数据
        output_file: 输出文件路径
    """
    logger.info(f"绘制权益曲线图...")
    
    fig, ax = plt.subplots(figsize=(14, 6))
    
    equity_df['date'] = pd.to_datetime(equity_df['date'])
    
    ax.plot(equity_df['date'], equity_df['equity'], linewidth=2, label='总权益', color='#2E86AB')
    ax.fill_between(equity_df['date'], equity_df['equity'], alpha=0.3, color='#2E86AB')
    
    # 标记初始资金线
    initial_capital = equity_df['equity'].iloc[0]
    ax.axhline(y=initial_capital, color='red', linestyle='--', linewidth=1, alpha=0.7, label='初始资金')
    
    ax.set_xlabel('日期', fontsize=12)
    ax.set_ylabel('权益 (元)', fontsize=12)
    ax.set_title('策略权益曲线', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    
    # 格式化x轴日期
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    plt.xticks(rotation=45)
    
    # 格式化y轴为货币
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f'{x/1e6:.2f}M'))
    
    plt.tight_layout()
    fig.savefig(output_file, dpi=150, bbox_inches='tight')
    logger.info(f"✓ 权益曲线已保存至: {output_file}")
    plt.close()


def plot_monthly_returns(equity_df: pd.DataFrame, output_file: Path):
    """
    绘制月度收益热力图
    
    Args:
        equity_df: 权益数据
        output_file: 输出文件路径
    """
    logger.info(f"绘制月度收益热力图...")
    
    equity_df['date'] = pd.to_datetime(equity_df['date'])
    equity_df['year'] = equity_df['date'].dt.year
    equity_df['month'] = equity_df['date'].dt.month
    
    # 计算每月收益
    monthly_returns = {}
    
    for year in sorted(equity_df['year'].unique()):
        year_data = equity_df[equity_df['year'] == year]
        
        for month in range(1, 13):
            month_data = year_data[year_data['month'] == month]
            
            if len(month_data) > 0:
                month_return = (month_data['equity'].iloc[-1] - month_data['equity'].iloc[0]) / month_data['equity'].iloc[0]
                monthly_returns[f"{year}-{month:02d}"] = month_return
    
    if not monthly_returns:
        logger.warning("无月度数据可绘制")
        return
    
    # 创建热力图数据
    months_df = pd.DataFrame(list(monthly_returns.items()), columns=['YearMonth', 'return'])
    months_df['year'] = months_df['YearMonth'].str[:4]
    months_df['month'] = months_df['YearMonth'].str[5:7]
    
    # 转换为矩阵格式
    pivot_df = months_df.pivot_table(values='return', index='year', columns='month', fill_value=0)
    
    fig, ax = plt.subplots(figsize=(12, 4))
    
    sns.heatmap(pivot_df * 100, annot=True, fmt='.1f', cmap='RdYlGn', center=0,
                cbar_kws={'label': '月收益率 (%)'}, ax=ax, vmin=-10, vmax=10)
    
    ax.set_title('月度收益率热力图 (%)', fontsize=14, fontweight='bold')
    ax.set_xlabel('月份', fontsize=12)
    ax.set_ylabel('年份', fontsize=12)
    
    plt.tight_layout()
    fig.savefig(output_file, dpi=150, bbox_inches='tight')
    logger.info(f"✓ 月度收益热力图已保存至: {output_file}")
    plt.close()


def plot_drawdown(equity_df: pd.DataFrame, output_file: Path):
    """
    绘制回撤曲线
    
    Args:
        equity_df: 权益数据
        output_file: 输出文件路径
    """
    logger.info(f"绘制回撤曲线...")
    
    equity_df['date'] = pd.to_datetime(equity_df['date'])
    
    # 计算最大回撤
    equity_df['running_max'] = equity_df['equity'].cummax()
    equity_df['drawdown'] = (equity_df['equity'] - equity_df['running_max']) / equity_df['running_max']
    
    max_drawdown = equity_df['drawdown'].min()
    max_drawdown_date = equity_df[equity_df['drawdown'] == max_drawdown]['date'].iloc[0]
    
    fig, ax = plt.subplots(figsize=(14, 6))
    
    colors = ['red' if x < 0 else 'green' for x in equity_df['drawdown']]
    ax.bar(equity_df['date'], equity_df['drawdown'] * 100, color=colors, alpha=0.7, width=1)
    
    ax.set_xlabel('日期', fontsize=12)
    ax.set_ylabel('回撤率 (%)', fontsize=12)
    ax.set_title(f'策略回撤曲线 (最大回撤: {max_drawdown*100:.2f}%)', fontsize=14, fontweight='bold')
    ax.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
    ax.grid(True, alpha=0.3, axis='y')
    
    # 格式化x轴日期
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    plt.xticks(rotation=45)
    
    plt.tight_layout()
    fig.savefig(output_file, dpi=150, bbox_inches='tight')
    logger.info(f"✓ 回撤曲线已保存至: {output_file}")
    plt.close()


def main():
    """主程序"""
    logger.info("=" * 60)
    logger.info("开始生成回测分析报告")
    logger.info("=" * 60)
    
    # 检查输入文件
    if not Path(CLEAN_OHLC_FILE).exists():
        logger.error(f"OHLC数据不存在: {CLEAN_OHLC_FILE}")
        return False
    
    # 加载数据
    logger.info("\n加载数据...")
    ohlc_df = load_parquet(Path(CLEAN_OHLC_FILE))
    
    if ohlc_df is None or ohlc_df.empty:
        logger.error("OHLC数据为空")
        return False
    
    # 加载交易记录（可能不存在）
    trade_log_df = None
    if Path(TRADE_LOG_FILE).exists():
        trade_log_df = load_csv(Path(TRADE_LOG_FILE))
        logger.info(f"已加载交易记录: {len(trade_log_df)} 条")
    else:
        logger.warning(f"交易记录不存在: {TRADE_LOG_FILE}")
        trade_log_df = pd.DataFrame()
    
    # 计算权益曲线
    equity_df = calculate_equity_curve(ohlc_df, trade_log_df)
    
    if equity_df is None or equity_df.empty:
        logger.error("权益曲线计算失败")
        return False
    
    # 生成图表
    logger.info("\n生成可视化图表...")
    
    try:
        plot_equity_curve(equity_df, Path(EQUITY_CURVE_FILE))
        plot_monthly_returns(equity_df, Path(RETURNS_HEATMAP_FILE))
        plot_drawdown(equity_df, Path(DRAWDOWN_FILE))
        
        logger.info("\n✓ 所有图表已生成")
        return True
        
    except Exception as e:
        logger.error(f"生成图表失败: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
