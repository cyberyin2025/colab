"""
缠论分析程序 - 纯 Python 实现，使用CSV数据文件
数据来源: 600011_daily.csv (600011 华能国际)
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import os

# 设置matplotlib支持中文显示
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题

class ChanLun:
    """缠论核心算法"""
    
    def __init__(self, df):
        self.df = df.reset_index(drop=True)
        self.n = len(df)
        self.bi_list = []      # 笔列表 [(start, end, start_price, end_price)]
        self.zs_list = []      # 中枢列表 [(start, end, zg, zd)]
        
    def find_fenxing(self):
        """找顶底分型"""
        highs = self.df['high'].values
        lows = self.df['low'].values
        
        tops = []    # 顶分型
        bottoms = [] # 底分型
        
        for i in range(1, self.n-1):
            # 顶分型：中间高点最高
            if highs[i] > highs[i-1] and highs[i] > highs[i+1]:
                tops.append((i, highs[i]))
            # 底分型：中间低点最低
            if lows[i] < lows[i-1] and lows[i] < lows[i+1]:
                bottoms.append((i, lows[i]))
                
        return tops, bottoms
    
    def merge_fenxing(self, tops, bottoms):
        """合并分型，生成笔的端点"""
        # 合并并排序
        points = []
        for t in tops:
            points.append((t[0], t[1], 'top'))
        for b in bottoms:
            points.append((b[0], b[1], 'bottom'))
        points.sort(key=lambda x: x[0])
        
        # 过滤相邻同类型
        filtered = []
        for p in points:
            if not filtered:
                filtered.append(p)
            elif p[2] != filtered[-1][2]:  # 类型交替
                filtered.append(p)
            else:  # 同类型，取更极端的
                if p[2] == 'top' and p[1] > filtered[-1][1]:
                    filtered[-1] = p
                elif p[2] == 'bottom' and p[1] < filtered[-1][1]:
                    filtered[-1] = p
                    
        return filtered
    
    def find_bi(self, points):
        """找笔"""
        if len(points) < 2:
            return []
        
        bi = []
        for i in range(len(points)-1):
            idx1, price1, type1 = points[i]
            idx2, price2, type2 = points[i+1]
            
            # 检查K线数量
            if idx2 - idx1 >= 4:  # 至少5根K线
                # 检查方向正确
                if type1 == 'bottom' and type2 == 'top' and price2 > price1:
                    bi.append((idx1, idx2, price1, price2, 'up'))
                elif type1 == 'top' and type2 == 'bottom' and price2 < price1:
                    bi.append((idx1, idx2, price1, price2, 'down'))
                    
        return bi
    
    def find_zhongshu(self, bi):
        """找中枢：连续三笔重叠"""
        if len(bi) < 3:
            return []
        
        zs = []
        for i in range(len(bi)-2):
            b1 = bi[i]
            b2 = bi[i+1]
            b3 = bi[i+2]
            
            # 计算每笔的价格区间
            b1_high = max(b1[2], b1[3])
            b1_low = min(b1[2], b1[3])
            b2_high = max(b2[2], b2[3])
            b2_low = min(b2[2], b2[3])
            b3_high = max(b3[2], b3[3])
            b3_low = min(b3[2], b3[3])
            
            # 三笔重叠区间
            zg = min(b1_high, b2_high, b3_high)
            zd = max(b1_low, b2_low, b3_low)
            
            if zg > zd:
                start = min(b1[0], b2[0], b3[0])
                end = max(b1[1], b2[1], b3[1])
                zs.append((start, end, zg, zd))
                
        return zs
    
    def run(self):
        """运行完整分析"""
        tops, bottoms = self.find_fenxing()
        points = self.merge_fenxing(tops, bottoms)
        self.bi_list = self.find_bi(points)
        self.zs_list = self.find_zhongshu(self.bi_list)
        return self.bi_list, self.zs_list


def load_stock_data_from_csv(csv_filename="600011_daily.csv"):
    """
    从CSV文件加载股票数据 (600011 华能国际)
    
    Parameters:
    -----------
    csv_filename : str, CSV文件名（默认600011_daily.csv）
    
    Returns:
    --------
    DataFrame : 包含 date, high, low, close 列
    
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
    print(f"数据范围: {df['date'].iloc[0]} 到 {df['date'].iloc[-1]}")
    print(f"股票代码: 600011 (华能国际)")
    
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


def plot_result(df, bi_list, zs_list):
    """绘图（黑色背景版本）"""
    # 创建黑色背景的图形
    fig, ax = plt.subplots(figsize=(16, 9), facecolor='black')
    ax.set_facecolor('black')
    
    # 绘制K线蜡烛图
    plot_candlestick(ax, df)
    
    # 绘制笔 - 使用蓝色线条连接每笔的端点
    if len(bi_list) > 0:
        # 按顺序连接每笔的端点（像chanlun5一样）
        for i in range(len(bi_list)):
            start, end, price1, price2, direction = bi_list[i]
            # 画这笔的线
            ax.plot([start, end], [price1, price2], color='#0080ff', linewidth=2, zorder=3)
            
            # 标记起点和终点（根据方向判断颜色）
            # 上涨笔：起点=绿色(底)，终点=红色(顶)
            # 下跌笔：起点=红色(顶)，终点=绿色(底)
            start_color = 'green' if direction == 'up' else 'red'
            end_color = 'red' if direction == 'up' else 'green'
            
            # 标记起点
            ax.scatter(start, price1, c=start_color, marker='o', s=50, zorder=4, 
                      edgecolors='white', linewidths=0.5)
            # 标记终点
            ax.scatter(end, price2, c=end_color, marker='o', s=50, zorder=4, 
                      edgecolors='white', linewidths=0.5)
    
    # 绘制中枢（确保中枢不重叠）
    last_zs_end = -1  # 记录上一个中枢的结束位置
    zs_count = 0  # 中枢计数
    
    for zs in zs_list:
        start, end, zg, zd = zs
        
        # 检查是否与上一个中枢重叠
        if start > last_zs_end:
            # 不重叠，可以画这个中枢
            zs_count += 1
            rect = patches.Rectangle(
                (start, zd), end - start, zg - zd,
                linewidth=2, edgecolor='#ffaa00', facecolor='#ffaa00', alpha=0.3,
                zorder=0
            )
            ax.add_patch(rect)
            ax.text((start+end)/2, zg, f'中枢{zs_count}', ha='center', fontsize=9, color='white', zorder=5)
            
            # 更新上一个中枢的结束位置
            last_zs_end = end
    
    # 设置标题和标签（白色文字）
    ax.set_title('缠论分析 - 600011 - K线 + 笔 + 中枢', fontsize=14, color='white')
    ax.set_xlabel('K线序号', fontsize=12, color='white')
    ax.set_ylabel('价格', fontsize=12, color='white')
    
    # 设置刻度颜色为白色
    ax.tick_params(colors='white')
    
    # 设置网格线颜色
    ax.grid(True, alpha=0.2, color='gray')
    
    # 设置y轴范围，留出一些边距
    price_range = df['high'].max() - df['low'].min()
    ax.set_ylim(df['low'].min() - price_range*0.05, df['high'].max() + price_range*0.05)
    
    plt.tight_layout()
    plt.show()


def plot_result_smooth(df, bi_list, zs_list):
    """
    绘图（平滑连接版本）- 合并连续同色的点，保留极值
    
    规则：
    - 如果出现 红-红 连续，保留价格更高的红点（真正的顶）
    - 如果出现 绿-绿 连续，保留价格更低的绿点（真正的底）
    - 然后用保留的点进行连接
    """
    # 创建黑色背景的图形
    fig, ax = plt.subplots(figsize=(16, 9), facecolor='black')
    ax.set_facecolor('black')
    
    # 绘制K线蜡烛图
    plot_candlestick(ax, df)
    
    # 收集所有端点（包括起点和终点）
    all_points = []
    if len(bi_list) > 0:
        # 第一笔的起点
        start, end, price1, price2, direction = bi_list[0]
        start_color = 'green' if direction == 'up' else 'red'
        all_points.append((start, price1, start_color))
        
        # 所有笔的终点（也是下一笔的起点）
        for i in range(len(bi_list)):
            start, end, price1, price2, direction = bi_list[i]
            end_color = 'red' if direction == 'up' else 'green'
            
            # 检查是否与上一个点重复（同一个位置）
            if len(all_points) > 0:
                last_x, last_y, last_color = all_points[-1]
                if end == last_x:
                    # 同一个位置，跳过（避免重复）
                    continue
            
            all_points.append((end, price2, end_color))
    
    # 处理连续同色的点：在中间插入相反颜色的点（放宽条件）
    filtered_points = []
    if len(all_points) > 0:
        i = 0
        while i < len(all_points):
            x1, y1, color1 = all_points[i]
            
            # 收集连续同色的点
            same_color_points = [(x1, y1, color1)]
            j = i + 1
            while j < len(all_points) and all_points[j][2] == color1:
                same_color_points.append(all_points[j])
                j += 1
            
            if len(same_color_points) == 1:
                # 只有一个点，直接保留
                filtered_points.append(same_color_points[0])
            else:
                # 有多个连续同色的点
                # 保留第一个和最后一个
                first_point = same_color_points[0]
                last_point = same_color_points[-1]
                
                # 在中间插入一个相反颜色的点（取中间位置的K线）
                mid_idx = (first_point[0] + last_point[0]) // 2
                mid_price = df['close'].iloc[mid_idx] if mid_idx < len(df) else (first_point[1] + last_point[1]) / 2
                
                # 相反颜色
                opposite_color = 'green' if color1 == 'red' else 'red'
                mid_point = (mid_idx, mid_price, opposite_color)
                
                # 添加三个点：第一个、中间插入的、最后一个
                filtered_points.append(first_point)
                filtered_points.append(mid_point)
                filtered_points.append(last_point)
            
            i = j  # 跳到下一组
    
    # 绘制过滤后的点
    for x, y, color in filtered_points:
        ax.scatter(x, y, c=color, marker='o', s=50, zorder=4, 
                  edgecolors='white', linewidths=0.5)
    
    # 连接过滤后的点
    for i in range(len(filtered_points) - 1):
        x1, y1, color1 = filtered_points[i]
        x2, y2, color2 = filtered_points[i + 1]
        ax.plot([x1, x2], [y1, y2], color='#0080ff', linewidth=2, zorder=3)
    
    # 绘制中枢（确保中枢不重叠）
    last_zs_end = -1
    zs_count = 0
    
    for zs in zs_list:
        start, end, zg, zd = zs
        
        if start > last_zs_end:
            zs_count += 1
            rect = patches.Rectangle(
                (start, zd), end - start, zg - zd,
                linewidth=2, edgecolor='#ffaa00', facecolor='#ffaa00', alpha=0.3,
                zorder=0
            )
            ax.add_patch(rect)
            ax.text((start+end)/2, zg, f'中枢{zs_count}', ha='center', fontsize=9, color='white', zorder=5)
            last_zs_end = end
    
    # 设置标题和标签
    ax.set_title('缠论分析 - 600011 - K线 + 笔 + 中枢(平滑连接)', fontsize=14, color='white')
    ax.set_xlabel('K线序号', fontsize=12, color='white')
    ax.set_ylabel('价格', fontsize=12, color='white')
    ax.tick_params(colors='white')
    ax.grid(True, alpha=0.2, color='gray')
    
    price_range = df['high'].max() - df['low'].min()
    ax.set_ylim(df['low'].min() - price_range*0.05, df['high'].max() + price_range*0.05)
    
    plt.tight_layout()
    plt.show()


# 运行 - 使用600011 CSV数据文件
if __name__ == "__main__":
    print("="*60)
    print("缠论分析程序 - 使用CSV数据 (600011 华能国际)")
    print("="*60)
    
    try:
        # 从CSV加载600011数据
        df = load_stock_data_from_csv("600011_daily.csv")
        
        # 运行缠论分析
        chan = ChanLun(df)
        bi, zs = chan.run()
        
        print(f"\n分析结果:")
        print(f"找到 {len(bi)} 条笔")
        print(f"找到 {len(zs)} 个中枢")
        
        # 选择绘图方式
        print("\n选择绘图方式:")
        print("1. 标准模式 (plot_result) - 严格按照笔连接")
        print("2. 平滑模式 (plot_result_smooth) - 跳过同色点连续连接")
        
        # 默认使用平滑模式
        use_smooth = True
        
        if use_smooth:
            print("\n使用平滑连接模式...")
            plot_result_smooth(df, bi, zs)
        else:
            print("\n使用标准模式...")
            plot_result(df, bi, zs)
        
    except FileNotFoundError as e:
        print(f"\n错误: {e}")
        print("\n解决方法:")
        print("1. 确保 600011_daily.csv 文件存在于当前目录")
        print("2. 运行 export_600011.py 导出数据: python export_600011.py")
    except Exception as e:
        print(f"\n错误: {e}")