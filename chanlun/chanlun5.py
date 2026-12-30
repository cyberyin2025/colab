"""
最简单版本 - 直接在图上画笔和中枢
使用CSV数据文件 (600011 华能国际)
数据来源: 600011_daily.csv
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import os

# 设置matplotlib支持中文显示
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题


def load_stock_data_from_csv(csv_filename="600011_daily.csv"):
    """
    从CSV文件加载股票数据 (600011 华能国际)
    
    Parameters:
    -----------
    csv_filename : str, CSV文件名（默认600011_daily.csv）
    
    Returns:
    --------
    DataFrame : 包含 date, open, high, low, close 列
    
    Raises:
    -------
    FileNotFoundError: 如果CSV文件不存在
    Exception: 其他错误
    """
    # 获取CSV文件路径（与脚本同目录）
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(script_dir, csv_filename)
    
    # 检查文件是否存在
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"数据文件不存在: {csv_path}\n请先运行 export_600011.py 导出数据")
    
    # 读取CSV
    df = pd.read_csv(csv_path)
    
    if df is None or len(df) == 0:
        raise Exception(f"CSV文件为空: {csv_path}")
    
    # 转换日期格式
    df['date'] = pd.to_datetime(df['date'])
    
    print(f"从CSV加载 {len(df)} 条K线数据")
    print(f"股票代码: 600011 (华能国际)")
    print(f"数据范围: {df['date'].iloc[0]} 到 {df['date'].iloc[-1]}")
    
    return df


def plot_candlestick(ax, df, width=0.6):
    """
    绘制K线蜡烛图（黑色背景版本）
    
    Parameters:
    -----------
    ax : matplotlib轴对象
    df : DataFrame, 包含 open, high, low, close 列
    width : float, K线宽度
    """
    for i in range(len(df)):
        open_price = df['open'].iloc[i]
        high_price = df['high'].iloc[i]
        low_price = df['low'].iloc[i]
        close_price = df['close'].iloc[i]
        
        # 确定颜色：涨为红色，跌为绿色（黑色背景用亮色）
        if close_price >= open_price:
            color = '#ff4444'  # 亮红色（涨）
            edge_color = '#ff4444'
        else:
            color = '#00cc66'  # 亮绿色（跌）
            edge_color = '#00cc66'
        
        # 绘制实体（开盘到收盘）
        height = abs(close_price - open_price)
        if height < 0.001:  # 处理十字星
            height = 0.01
        rect = patches.Rectangle(
            (i - width/2, min(open_price, close_price)),
            width, height,
            facecolor=color,
            edgecolor=edge_color,
            linewidth=1,
            zorder=2
        )
        ax.add_patch(rect)
        
        # 绘制影线（最高到最低）
        ax.plot([i, i], [low_price, high_price], 
                color=edge_color, linewidth=0.8, zorder=1)


def analyze_and_plot(df, stock_code="600011"):
    """
    缠论分析并绘图（黑色背景版本）
    
    Parameters:
    -----------
    df : DataFrame, 包含 open, high, low, close 列
    stock_code : str, 股票代码（用于标题显示）
    """
    price = df['close'].values
    high = df['high'].values
    low = df['low'].values
    n = len(price)
    
    # 找拐点（简化版笔）
    peaks = []
    valleys = []
    window = 5

    for i in range(window, n - window):
        if price[i] == max(price[i-window:i+window+1]):
            peaks.append((i, price[i]))
        if price[i] == min(price[i-window:i+window+1]):
            valleys.append((i, price[i]))

    # 合并排序
    points = []
    for p in peaks:
        points.append((p[0], p[1], 'top'))
    for v in valleys:
        points.append((v[0], v[1], 'bottom'))
    points.sort(key=lambda x: x[0])

    # 过滤得到笔端点
    filtered = []
    for p in points:
        if not filtered:
            filtered.append(p)
        elif p[2] != filtered[-1][2]:
            filtered.append(p)

    # 绘图（黑色背景）
    fig, ax = plt.subplots(figsize=(14, 8), facecolor='black')
    ax.set_facecolor('black')

    # 绘制K线蜡烛图
    plot_candlestick(ax, df)

    # 画笔 - 蓝色连续线条
    for i in range(len(filtered)-1):
        x1, y1, t1 = filtered[i]
        x2, y2, t2 = filtered[i+1]
        ax.plot([x1, x2], [y1, y2], color='#0080ff', linewidth=2, zorder=3)
        # 顶分型用红色，底分型用绿色，白色边框
        ax.scatter(x1, y1, c='red' if t1=='top' else 'green', s=50, zorder=4, 
                   edgecolors='white', linewidths=0.5)
        ax.scatter(x2, y2, c='red' if t2=='top' else 'green', s=50, zorder=4,
                   edgecolors='white', linewidths=0.5)

    # 画中枢（连续三笔重叠，确保中枢不重叠）
    if len(filtered) >= 6:
        last_zs_end = -1  # 记录上一个中枢的结束位置
        zs_count = 0  # 中枢计数
        
        i = 0
        while i <= len(filtered) - 6:
            x1, y1, _ = filtered[i]
            x2, y2, _ = filtered[i+2]
            x3, y3, _ = filtered[i+4]
            
            y_high = max(y1, y2, y3)
            y_low = min(y1, y2, y3)
            
            # 检查是否满足中枢条件：有重叠且跨度足够
            if y_high > y_low and x3 - x1 > 10:
                # 检查是否与上一个中枢重叠
                if x1 > last_zs_end:
                    # 不重叠，可以画这个中枢
                    rect = patches.Rectangle(
                        (x1, y_low), x3 - x1, y_high - y_low,
                        edgecolor='#ffaa00', facecolor='#ffaa00', alpha=0.3, linewidth=2,
                        zorder=0
                    )
                    ax.add_patch(rect)
                    zs_count += 1
                    ax.text(x1 + (x3-x1)/2, y_high, f'中枢{zs_count}', ha='center', fontsize=9, 
                            color='white', zorder=5)
                    
                    # 更新上一个中枢的结束位置
                    last_zs_end = x3
                    
                    # 跳过已使用的笔，从当前中枢之后开始找下一个中枢
                    i += 6
                else:
                    # 与上一个中枢重叠，跳过这个起点，尝试下一个
                    i += 2
            else:
                # 不满足中枢条件，继续下一个位置
                i += 2

    # 设置标题和标签（白色文字）
    ax.set_title(f'缠论分析 - {stock_code} - K线 + 笔 + 中枢', fontsize=14, color='white')
    ax.set_xlabel('K线序号', fontsize=12, color='white')
    ax.set_ylabel('价格', fontsize=12, color='white')
    
    # 设置刻度颜色为白色
    ax.tick_params(colors='white')
    
    # 设置网格线颜色
    ax.grid(True, alpha=0.2, color='gray')
    
    # 设置y轴范围
    price_range = df['high'].max() - df['low'].min()
    ax.set_ylim(df['low'].min() - price_range*0.05, df['high'].max() + price_range*0.05)
    
    plt.tight_layout()
    plt.show()
    
    return filtered


# 运行
if __name__ == "__main__":
    print("="*60)
    print("缠论分析 - 使用CSV数据 (600011 华能国际)")
    print("="*60)
    
    try:
        # 从CSV加载600011数据
        df = load_stock_data_from_csv("600011_daily.csv")
        
        # 分析并绘图
        points = analyze_and_plot(df, stock_code="600011")
        
        print(f"\n分析完成！")
        print(f"识别到 {len(points)} 个分型点")
        
    except FileNotFoundError as e:
        print(f"\n错误: {e}")
        print("\n解决方法:")
        print("1. 确保 600011_daily.csv 文件存在于当前目录")
        print("2. 运行 export_600011.py 导出数据: python export_600011.py")
    except Exception as e:
        print(f"\n错误: {e}")
