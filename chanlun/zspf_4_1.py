"""
zspf_4_1.py - 缠论中枢结构评分系统 v4.1 (增强版桌面GUI)
基于 DeepSeek 缠论中枢结构量化评估方案实现
使用 finplot 提供交互式K线图（支持鼠标滚轮缩放、拖拽平移）

功能：
1. 从 DuckDB 数据库读取股票日线数据
2. 实时计算笔、线段、中枢
3. V3版评分：笔结构评分(100分制) + 线段结构评分(100分制) = 总分(0-110分)
4. 交互式GUI：鼠标滚轮缩放、拖拽平移、十字光标显示信息
5. 双图显示：主图（K线+笔+线段+中枢）+ 副图（评分曲线）
6. 参数可调：分型窗口、最小笔数、中枢参数等

增强功能（v4.1）：
- 笔颜色改为白色（黑底更显眼）
- 所有周期默认200根K线
- 界面尺寸增大（宽度和高度都翻倍）
- 参数控制面板，可实时调整核心参数
- 详细的参数说明和注释

作者：AI Assistant
日期：2026-03-29
版本：v4.1
"""

import sys
import os
import numpy as np
import pandas as pd
from typing import List, Tuple, Optional, Dict
from datetime import datetime

# 添加项目路径
script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

src_dir = os.path.join(os.path.dirname(os.path.dirname(script_dir)), 'src')
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

# 导入 Tkinter
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading

# 导入 finplot
try:
    import finplot as fplt
    FINPLOT_AVAILABLE = True
    
    # 设置 finplot 样式（通达信风格）
    fplt.background                 = '#080808'
    fplt.odd_plot_background        = '#080808'
    fplt.color                      = '#d0d0d0'
    fplt.cross_color                = '#666666'
    fplt.grid_color                 = '#222222'
    fplt.bull_color                 = '#ff4444'
    fplt.bear_color                 = '#00cc00'
    fplt.bull_border_color          = '#ff4444'
    fplt.bear_border_color          = '#00cc00'
    fplt.volume_bull_color          = '#ff4444'
    fplt.volume_bear_color          = '#00cc00'
    fplt.sma_colors                 = ['#ffff00','#00a0ff','#ff00ff','#ffffff']
    fplt.cross_hair_font_color      = '#ffffff'
    fplt.background_plot            = '#080808'
    fplt.axis_color                 = '#444444'
    
except ImportError:
    FINPLOT_AVAILABLE = False
    print("警告: finplot 未安装，请运行: pip install finplot")

# 导入数据库配置
try:
    from shared.tdxdata.db_config import get_db_path
except ImportError:
    def get_db_path():
        return 'd:/myproject/mytrade/data/database/finance_data.duckdb'

import duckdb

# ============================================
# 核心可调参数（带中文说明）
# ============================================

# 笔识别参数
FENXING_WINDOW = 2          # 分型窗口大小：使用N根K线确认分型（当前=2）
                            # 窗口越小越容易形成分型，可降低到1或增加到3
MIN_BI_COUNT = 4            # 最小笔数：进入线段识别逻辑的最小笔数（当前=4）
                            # 可降低到3，更容易进入线段识别

# 中枢识别参数
ZHONGSHU_SPAN = 5           # 中枢跨度：三笔的时间跨度必须大于此值（当前=5）
                            # 可降低或取消，更容易形成中枢
ZHONGSHU_STEP_FORMED = 6    # 形成后步进：形成中枢后跳过的端点数（当前=6=跳过三笔）
                            # 可改为2，形成更多中枢
ZHONGSHU_STEP_NONE = 2      # 未形成步进：未形成中枢时跳过的端点数（当前=2=下一组三笔）

# 趋势过滤参数
ZHONGSHU_TREND_THRESHOLD = 1.0      # 趋势强度阈值：越大越宽松（当前=1.0）
ZHONGSHU_MIN_OVERLAP_RATIO = 0.25   # 最小重叠区占比：越大越严格（当前=0.25）
ENABLE_TREND_FILTER = True          # 是否启用趋势过滤

# ============================================
# 缠论核心概念定义
# ============================================
#
# 1. 笔（Bi）的形成逻辑
#    - 基础构件：顶分型 + 底分型交替连接
#    - 分型确认：使用FENXING_WINDOW根K线确认
#      * 顶分型：最高价是前后window根K线范围内的最大值
#      * 底分型：最低价是前后window根K线范围内的最小值
#    - 交替过滤：顶底必须交替出现（顶→底→顶→底...）
#    - 连续性：笔端点按时间顺序连接
#
# 2. 线段（Segment）的形成逻辑
#    - 构成基础：至少3笔构成一个线段
#    - 特征序列：
#      * 上涨线段（从底开始）：取所有顶作为特征点
#      * 下跌线段（从顶开始）：取所有底作为特征点
#    - 分型判断：特征序列形成分型时线段结束
#      * 顶分型：中间点 >= 左边 或 中间点 >= 右边
#      * 底分型：中间点 <= 左边 或 中间点 <= 右边
#    - 包含处理：保留更极端的点，所有特征点都添加
#
# 3. 中枢（Zhongshu）的形成逻辑
#    - 构成基础：连续3笔的价格重叠区间
#    - 重叠区间计算：
#      * 中枢高点 ZG = min(三笔的高点)
#      * 中枢低点 ZD = max(三笔的低点)
#      * 必须有 ZG > ZD（有实际重叠）
#    - 时间跨度：三笔的时间跨度必须 > ZHONGSHU_SPAN根K线
#    - 连续性：必须是连续的三笔（笔1→笔2→笔3）
#
# ============================================

# ============================================
# 缠论核心计算函数
# ============================================

def find_bi_points(df: pd.DataFrame, window: int = FENXING_WINDOW) -> List[Tuple]:
    """
    找笔的端点（顶底分型交替）
    
    参数:
        df: DataFrame包含high, low列
        window: 分型窗口大小，默认使用全局参数FENXING_WINDOW
    
    返回:
        列表，每个元素为(idx, price, type)，type为'top'或'bottom'
    """
    high = df['high'].values
    low = df['low'].values
    n = len(high)
    
    peaks = []
    valleys = []
    
    # 在窗口范围内寻找极值点
    for i in range(window, n - window):
        # 顶分型：最高价是前后window根K线范围内的最大值
        if high[i] == max(high[i-window:i+window+1]):
            peaks.append((i, high[i]))
        # 底分型：最低价是前后window根K线范围内的最小值
        if low[i] == min(low[i-window:i+window+1]):
            valleys.append((i, low[i]))
    
    # 合并顶底分型点
    points = []
    for p in peaks:
        points.append((p[0], p[1], 'top'))
    for v in valleys:
        points.append((v[0], v[1], 'bottom'))
    points.sort(key=lambda x: x[0])
    
    # 过滤：顶底必须交替出现
    filtered = []
    for p in points:
        if not filtered:
            filtered.append(p)
        elif p[2] != filtered[-1][2]:  # 类型不同才添加（顶底交替）
            filtered.append(p)
    
    return filtered


def find_segments_by_feature_sequence(bi_points: List, min_bi_count: int = MIN_BI_COUNT) -> List[Tuple]:
    """
    基于特征序列分型的线段识别
    
    参数:
        bi_points: 笔端点列表
        min_bi_count: 最小笔数，默认使用全局参数MIN_BI_COUNT
    
    返回:
        线段列表，每个元素为(start_idx, end_idx, start_price, end_price, direction)
        direction为'up'或'down'
    """
    if len(bi_points) < min_bi_count:
        return []
    
    segments = []
    n = len(bi_points)
    seg_start_idx = 0
    seg_start_price = bi_points[0][1]
    seg_start_type = bi_points[0][2]
    
    i = 1
    feature_seq = []
    
    while i < n:
        curr_idx = bi_points[i][0]
        curr_price = bi_points[i][1]
        curr_type = bi_points[i][2]
        
        # 判断是否为特征点
        is_feature_point = False
        if seg_start_type == 'bottom' and curr_type == 'top':
            is_feature_point = True  # 上涨线段，取顶为特征点
        elif seg_start_type == 'top' and curr_type == 'bottom':
            is_feature_point = True  # 下跌线段，取底为特征点
        
        if is_feature_point:
            # 包含处理：保留更极端的点
            if feature_seq:
                last_idx, last_price = feature_seq[-1]
                if seg_start_type == 'bottom':
                    if curr_price > last_price:
                        feature_seq[-1] = (curr_idx, curr_price)
                else:
                    if curr_price < last_price:
                        feature_seq[-1] = (curr_idx, curr_price)
            
            feature_seq.append((curr_idx, curr_price))
            
            # 特征序列形成分型时线段结束
            if len(feature_seq) >= 3:
                f1 = feature_seq[-3]
                f2 = feature_seq[-2]
                f3 = feature_seq[-1]
                
                if seg_start_type == 'bottom':
                    # 上涨线段：顶分型结束（中间点 >= 左边 或 >= 右边）
                    if f2[1] >= f1[1] or f2[1] >= f3[1]:
                        end_idx = f2[0]
                        end_price = f2[1]
                        segments.append((bi_points[seg_start_idx][0], end_idx, 
                                         seg_start_price, end_price, 'up'))
                        # 新线段从结束点开始
                        for j in range(seg_start_idx, n):
                            if bi_points[j][0] == end_idx:
                                seg_start_idx = j
                                break
                        seg_start_price = bi_points[seg_start_idx][1]
                        seg_start_type = bi_points[seg_start_idx][2]
                        feature_seq = []
                        i = seg_start_idx
                        continue
                else:
                    # 下跌线段：底分型结束（中间点 <= 左边 或 <= 右边）
                    if f2[1] <= f1[1] or f2[1] <= f3[1]:
                        end_idx = f2[0]
                        end_price = f2[1]
                        segments.append((bi_points[seg_start_idx][0], end_idx,
                                         seg_start_price, end_price, 'down'))
                        for j in range(seg_start_idx, n):
                            if bi_points[j][0] == end_idx:
                                seg_start_idx = j
                                break
                        seg_start_price = bi_points[seg_start_idx][1]
                        seg_start_type = bi_points[seg_start_idx][2]
                        feature_seq = []
                        i = seg_start_idx
                        continue
        
        i += 1
    
    return segments


def get_bi_zhongshu_list(bi_points: List, 
                         span: int = ZHONGSHU_SPAN,
                         step_formed: int = ZHONGSHU_STEP_FORMED,
                         step_none: int = ZHONGSHU_STEP_NONE) -> List[Tuple]:
    """
    提取笔中枢列表
    
    参数:
        bi_points: 笔端点列表
        span: 中枢跨度，默认使用全局参数ZHONGSHU_SPAN
        step_formed: 形成后步进，默认使用全局参数ZHONGSHU_STEP_FORMED
        step_none: 未形成步进，默认使用全局参数ZHONGSHU_STEP_NONE
    
    返回:
        中枢列表，每个元素为(start_idx, end_idx, low, high)
    """
    zs_list = []
    if len(bi_points) < 6:
        return zs_list
    
    i = 0
    last_end = -1
    
    while i <= len(bi_points) - 6:
        p0, p1, p2, p3 = bi_points[i:i+4]
        
        def get_bi_low_high(a, b):
            """获取笔的低点和高点"""
            if a[2] == 'bottom':
                return a[1], b[1]  # 底分型：低点, 高点
            else:
                return b[1], a[1]  # 顶分型：低点, 高点
        
        # 计算三笔的重叠区间
        l1, h1 = get_bi_low_high(p0, p1)
        l2, h2 = get_bi_low_high(p1, p2)
        l3, h3 = get_bi_low_high(p2, p3)
        
        # 中枢区间 = 三笔的重叠部分
        zl = max(l1, l2, l3)  # 中枢低点 = max(三笔低点)
        zh = min(h1, h2, h3)  # 中枢高点 = min(三笔高点)
        xs = p0[0]            # 起始索引
        xe = p3[0]            # 结束索引
        
        # 验证中枢有效性
        valid = (zh > zl) and (xe - xs > span)  # 有重叠且时间跨度足够
        
        if valid and xs > last_end:
            zs_list.append((xs, xe, zl, zh))
            last_end = xe
            i += step_formed  # 形成中枢后跳过指定端点数
        else:
            i += step_none    # 未形成中枢，跳到下一组三笔
    
    return zs_list


# ============================================
# V3版评分计算函数
# ============================================

def calculate_price_position_score(current_price: float, highest: float, lowest: float) -> int:
    """
    计算当前价格位置评分（0-30分）
    
    评分规则:
        30分: 价格 > 最高
        20分: 最高 >= 价格 > 中点
        10分: 中点 >= 价格 > 最低
         0分: 价格 <= 最低
    """
    mid = (highest + lowest) / 2
    
    if current_price > highest:
        return 30
    elif current_price > mid:
        return 20
    elif current_price > lowest:
        return 10
    else:
        return 0


def calculate_bi_structure_score(bi_points: List, close: np.ndarray, n: int) -> np.ndarray:
    """
    计算笔结构评分（内部0-100分，加权后0-60分）
    
    评分逻辑:
        1. 取当前笔及前3个笔端点（共4个点）
        2. 计算结构分（70/50/30/0分）基于H1,H2,L1,L2的关系
        3. 计算位置分（30/20/10/0分）基于当前价格在区间内的位置
        4. 总分 = (结构分 + 位置分) * 0.6
    """
    score = np.zeros(n)
    
    if len(bi_points) < 4:
        return score
    
    for i in range(n):
        # 找到当前K线所在的笔
        current_bi_idx = -1
        for j in range(len(bi_points) - 1):
            if bi_points[j][0] <= i <= bi_points[j+1][0]:
                current_bi_idx = j
                break
        
        if current_bi_idx < 3:
            continue
        
        # 取最近4个端点
        p0, p1, p2, p3 = bi_points[current_bi_idx-3:current_bi_idx+1]
        
        # 确定H1,L1（最近两个端点）和H2,L2（前两个端点）
        if p3[2] == 'top':
            H1, L1 = p3[1], p2[1]
        else:
            H1, L1 = p2[1], p3[1]
        
        if p1[2] == 'top':
            H2, L2 = p1[1], p0[1]
        else:
            H2, L2 = p0[1], p1[1]
        
        # 结构评分（70分制）
        if H1 > H2 and L1 >= L2:
            structure_score = 70  # 最强结构：新高且不跌破前低
        elif H1 > H2 and L1 < L2:
            structure_score = 50  # 较强结构：新高但跌破前低
        elif H1 <= H2 and L1 >= L2:
            structure_score = 30  # 较弱结构：未新高但守住前低
        else:
            structure_score = 0   # 最弱结构：未新高且跌破前低
        
        # 位置评分（30分制）
        highest = max(H1, H2)
        lowest = min(L1, L2)
        position_score = calculate_price_position_score(close[i], highest, lowest)
        
        # 加权（内部100分制 -> 加权60分制）
        total_internal = structure_score + position_score
        score[i] = total_internal * 0.6
    
    return score


def get_segment_weight(segment_count: int) -> float:
    """
    根据线段数量返回权重系数
    
    权重规则:
        4条及以上: 0.5 (50分制)
        3条: 0.4 (40分制)
        2条: 0.35 (35分制)
        1条: 0.2 (20分制)
        0条: 0.0
    """
    if segment_count >= 4:
        return 0.5
    elif segment_count == 3:
        return 0.4
    elif segment_count == 2:
        return 0.35
    elif segment_count == 1:
        return 0.2
    else:
        return 0.0


def calculate_segment_structure_score(segments: List, close: np.ndarray, n: int) -> np.ndarray:
    """
    计算线段结构评分（内部0-100分，加权后0-50分）
    
    评分逻辑:
        根据当前线段与前面线段的关系判断结构强度
        同时考虑当前价格在前线段区间内的位置
    """
    score = np.zeros(n)
    segment_count = len(segments)
    
    if segment_count == 0:
        return score
    
    weight = get_segment_weight(segment_count)
    
    for i in range(n):
        # 找到当前K线所在的线段
        current_seg_idx = -1
        for j in range(len(segments)):
            if segments[j][0] <= i <= segments[j][1]:
                current_seg_idx = j
                break
        
        if current_seg_idx < 0:
            continue
        
        curr_seg = segments[current_seg_idx]
        curr_direction = curr_seg[4]
        
        structure_score = 0
        
        # 根据前面线段的数量和关系评分
        if segment_count >= 3 and current_seg_idx >= 2:
            # 有至少2条前线段，可以比较
            seg0 = segments[current_seg_idx-2]
            seg1 = segments[current_seg_idx-1]
            
            h_prev = max(seg0[2], seg0[3])
            l_prev = min(seg0[2], seg0[3])
            
            if curr_direction == 'up':
                if close[i] > h_prev:
                    structure_score = 70
                elif close[i] > l_prev:
                    structure_score = 50
                else:
                    structure_score = 0
            else:
                if close[i] < l_prev:
                    structure_score = 0
                elif close[i] < h_prev:
                    structure_score = 20
                else:
                    structure_score = 40
        
        elif segment_count >= 2 and current_seg_idx >= 1:
            # 有1条前线段
            seg0 = segments[current_seg_idx-1]
            
            h_first = max(seg0[2], seg0[3])
            l_first = min(seg0[2], seg0[3])
            
            if curr_direction == 'up':
                if close[i] > h_first:
                    structure_score = 70
                elif close[i] > l_first:
                    structure_score = 50
                else:
                    structure_score = 0
            else:
                if close[i] < l_first:
                    structure_score = 0
                elif close[i] < h_first:
                    structure_score = 20
                else:
                    structure_score = 40
        
        elif segment_count >= 1:
            # 只有当前线段
            seg = segments[current_seg_idx]
            h_seg = max(seg[2], seg[3])
            l_seg = min(seg[2], seg[3])
            
            if curr_direction == 'up':
                if close[i] > seg[2]:
                    structure_score = 70
                elif close[i] > l_seg:
                    structure_score = 50
                else:
                    structure_score = 10
            else:
                if close[i] < seg[3]:
                    structure_score = 0
                elif close[i] > seg[2]:
                    structure_score = 40
                else:
                    structure_score = 20
        
        # 位置评分
        if segment_count >= 2 and current_seg_idx >= 1:
            highest = max(segments[current_seg_idx-1][2], segments[current_seg_idx-1][3])
            lowest = min(segments[current_seg_idx-1][2], segments[current_seg_idx-1][3])
        elif segment_count >= 1:
            highest = max(segments[0][2], segments[0][3])
            lowest = min(segments[0][2], segments[0][3])
        else:
            highest = lowest = close[i]
        
        position_score = calculate_price_position_score(close[i], highest, lowest)
        
        # 加权
        total_internal = structure_score + position_score
        score[i] = total_internal * weight
    
    return score


def calculate_all_scores_v3(df: pd.DataFrame, bi_points: List, segments: List) -> Dict[str, np.ndarray]:
    """
    V3版评分计算
    
    评分组成:
        笔结构评分：0-60分（基于最近4个笔端点）
        线段结构评分：0-50分（基于线段关系，权重根据线段数量）
        总分：0-110分
    
    返回:
        字典包含: total(总分), bi(笔加权分), segment(线段加权分), 
                bi_raw(笔原始分0-100), seg_raw(线段原始分0-100)
    """
    n = len(df)
    close = df['close'].values
    
    score_bi_weighted = calculate_bi_structure_score(bi_points, close, n)
    score_bi_raw = score_bi_weighted / 0.6
    
    score_seg_weighted = calculate_segment_structure_score(segments, close, n)
    segment_count = len(segments)
    weight = get_segment_weight(segment_count)
    if weight > 0:
        score_seg_raw = score_seg_weighted / weight
    else:
        score_seg_raw = np.zeros(n)
    
    total_score = score_bi_weighted + score_seg_weighted
    
    return {
        'total': total_score,
        'bi': score_bi_weighted,
        'segment': score_seg_weighted,
        'bi_raw': score_bi_raw,
        'seg_raw': score_seg_raw
    }


# ============================================
# 数据库操作函数
# ============================================

def load_stock_data_from_db(code: str, bars: int = 200) -> pd.DataFrame:
    """
    从数据库加载股票数据
    
    参数:
        code: 股票代码（如'600011'或'sh600011'）
        bars: K线根数，默认200根
    
    返回:
        DataFrame包含trade_date, open, high, low, close, volume, amount列
    """
    db_path = get_db_path()
    
    try:
        conn = duckdb.connect(db_path)
        
        # 标准化股票代码
        code_lower = code.lower()
        if code_lower.startswith('sh') or code_lower.startswith('sz') or code_lower.startswith('bj'):
            db_code = code_lower
        else:
            if code_lower.startswith('6') or code_lower.startswith('5'):
                db_code = 'sh' + code_lower
            else:
                db_code = 'sz' + code_lower
        
        query = """
            SELECT trade_date, open, high, low, close, volume, amount
            FROM kline_daily
            WHERE code = ?
            ORDER BY trade_date DESC
            LIMIT ?
        """
        result = conn.execute(query, [db_code, bars]).fetchall()
        conn.close()
        
        if not result:
            return pd.DataFrame()
        
        df = pd.DataFrame(result, 
                         columns=['trade_date', 'open', 'high', 'low', 'close', 'volume', 'amount'])
        df = df.iloc[::-1].reset_index(drop=True)
        
        return df
        
    except Exception as e:
        print(f"加载数据失败: {e}")
        return pd.DataFrame()


# ============================================
# GUI 类
# ============================================

class ChanlunScoreApp:
    """缠论中枢结构评分系统 GUI"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("缠论中枢结构评分系统 v4.1")
        # 界面尺寸：宽度1200，高度800
        self.root.geometry("1200x800")
        
        # 当前数据
        self.current_df = None
        self.current_code = None
        self.bi_points = []
        self.segments = []
        self.zs_list = []
        self.scores = None
        
        # 周期选择变量
        self.period_var = tk.StringVar(value='daily')
        
        # 参数变量（用于界面控制）
        # 笔参数
        self.fenxing_window_var = tk.IntVar(value=FENXING_WINDOW)
        self.min_bi_count_var = tk.IntVar(value=MIN_BI_COUNT)
        # 线段参数
        self.seg_feature_window_var = tk.IntVar(value=3)  # 线段特征序列窗口
        self.seg_min_count_var = tk.IntVar(value=MIN_BI_COUNT)  # 线段最小笔数
        # 中枢参数
        self.zs_span_var = tk.IntVar(value=ZHONGSHU_SPAN)
        self.zs_step_formed_var = tk.IntVar(value=ZHONGSHU_STEP_FORMED)
        self.zs_step_none_var = tk.IntVar(value=ZHONGSHU_STEP_NONE)
        
        self._create_widgets()
    
    def _create_widgets(self):
        """创建GUI组件"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # ========== 第一行：股票代码、K线根数、周期选择、开始分析按钮 ==========
        top_frame = ttk.Frame(main_frame)
        top_frame.pack(fill=tk.X, pady=5)
        
        # 股票代码
        ttk.Label(top_frame, text="股票代码:", font=('Microsoft YaHei', 11)).pack(side=tk.LEFT, padx=(0, 5))
        self.code_entry = ttk.Entry(top_frame, font=('Microsoft YaHei', 11), width=12)
        self.code_entry.insert(0, "600011")
        self.code_entry.pack(side=tk.LEFT, padx=(0, 15))
        
        # K线根数
        ttk.Label(top_frame, text="K线根数:", font=('Microsoft YaHei', 11)).pack(side=tk.LEFT, padx=(0, 5))
        self.bars_entry = ttk.Entry(top_frame, font=('Microsoft YaHei', 11), width=8)
        self.bars_entry.insert(0, "200")
        self.bars_entry.pack(side=tk.LEFT, padx=(0, 15))
        
        # 周期选择
        period_frame = ttk.LabelFrame(top_frame, text="周期", padding="5")
        period_frame.pack(side=tk.LEFT, padx=(0, 15))
        
        self.period_var = tk.StringVar(value='daily')
        periods = [
            ('日线', 'daily'),
            ('60分钟', '60min'),
            ('30分钟', '30min'),
            ('15分钟', '15min'),
            ('5分钟', '5min')
        ]
        for text, value in periods:
            tk.Radiobutton(period_frame, text=text, variable=self.period_var, 
                          value=value, font=('Microsoft YaHei', 10)).pack(side=tk.LEFT, padx=5)
        
        # 开始分析按钮（缩小）
        self.analyze_btn = tk.Button(top_frame, text="开始分析", 
                                     font=('Microsoft YaHei', 11, 'bold'),
                                     bg='#4ecdc4', fg='white',
                                     width=12,
                                     command=self.start_analysis)
        self.analyze_btn.pack(side=tk.LEFT, padx=(10, 0))
        
        # 恢复默认按钮
        self.reset_btn = tk.Button(top_frame, text="恢复默认", 
                                   font=('Microsoft YaHei', 11),
                                   bg='#f0f0f0', fg='#333333',
                                   width=10,
                                   command=self.reset_defaults)
        self.reset_btn.pack(side=tk.LEFT, padx=(10, 0))
        
        # 状态标签
        self.status_label = ttk.Label(top_frame, text="就绪", 
                                     font=('Microsoft YaHei', 10))
        self.status_label.pack(side=tk.LEFT, padx=(20, 0))
        
        # ========== 第二行：参数控制区域（横向排列） ==========
        params_frame = ttk.LabelFrame(main_frame, text="核心参数控制", padding="10")
        params_frame.pack(fill=tk.X, pady=10)
        
        # 使用横向布局，三个参数组并排
        params_container = ttk.Frame(params_frame)
        params_container.pack(fill=tk.X)
        
        # ----- 笔识别参数（左）-----
        bi_frame = ttk.LabelFrame(params_container, text="笔识别参数", padding="8")
        bi_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        # 分型窗口
        bi_row1 = ttk.Frame(bi_frame)
        bi_row1.pack(fill=tk.X, pady=2)
        ttk.Label(bi_row1, text="分型窗口:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(bi_row1, from_=1, to=100, textvariable=self.fenxing_window_var, width=5).pack(side=tk.LEFT, padx=3)
        
        # 最小笔数
        bi_row2 = ttk.Frame(bi_frame)
        bi_row2.pack(fill=tk.X, pady=2)
        ttk.Label(bi_row2, text="最小笔数:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(bi_row2, from_=1, to=100, textvariable=self.min_bi_count_var, width=5).pack(side=tk.LEFT, padx=3)
        
        # ----- 线段识别参数（中）-----
        seg_frame = ttk.LabelFrame(params_container, text="线段识别参数", padding="8")
        seg_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        
        # 特征序列窗口
        seg_row1 = ttk.Frame(seg_frame)
        seg_row1.pack(fill=tk.X, pady=2)
        ttk.Label(seg_row1, text="特征窗口:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(seg_row1, from_=1, to=100, textvariable=self.seg_feature_window_var, width=5).pack(side=tk.LEFT, padx=3)
        
        # 线段最小笔数
        seg_row2 = ttk.Frame(seg_frame)
        seg_row2.pack(fill=tk.X, pady=2)
        ttk.Label(seg_row2, text="最小笔数:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(seg_row2, from_=1, to=100, textvariable=self.seg_min_count_var, width=5).pack(side=tk.LEFT, padx=3)
        
        # ----- 中枢识别参数（右）-----
        zs_frame = ttk.LabelFrame(params_container, text="中枢识别参数", padding="8")
        zs_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        # 中枢跨度
        zs_row1 = ttk.Frame(zs_frame)
        zs_row1.pack(fill=tk.X, pady=2)
        ttk.Label(zs_row1, text="中枢跨度:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(zs_row1, from_=1, to=100, textvariable=self.zs_span_var, width=5).pack(side=tk.LEFT, padx=3)
        
        # 形成后步进
        zs_row2 = ttk.Frame(zs_frame)
        zs_row2.pack(fill=tk.X, pady=2)
        ttk.Label(zs_row2, text="形成步进:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(zs_row2, from_=1, to=100, textvariable=self.zs_step_formed_var, width=5).pack(side=tk.LEFT, padx=3)
        
        # 未形成步进
        zs_row3 = ttk.Frame(zs_frame)
        zs_row3.pack(fill=tk.X, pady=2)
        ttk.Label(zs_row3, text="未形成步进:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(zs_row3, from_=1, to=100, textvariable=self.zs_step_none_var, width=5).pack(side=tk.LEFT, padx=3)
        
        # ========== 第三行：分析结果 ==========
        result_frame = ttk.LabelFrame(main_frame, text="分析结果", padding="10")
        result_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.result_text = scrolledtext.ScrolledText(result_frame, 
                                                     font=('Consolas', 10),
                                                     wrap=tk.WORD,
                                                     height=20)
        self.result_text.pack(fill=tk.BOTH, expand=True)
    
    def reset_defaults(self):
        """恢复默认参数"""
        self.fenxing_window_var.set(FENXING_WINDOW)
        self.min_bi_count_var.set(MIN_BI_COUNT)
        self.seg_feature_window_var.set(3)
        self.seg_min_count_var.set(MIN_BI_COUNT)
        self.zs_span_var.set(ZHONGSHU_SPAN)
        self.zs_step_formed_var.set(ZHONGSHU_STEP_FORMED)
        self.zs_step_none_var.set(ZHONGSHU_STEP_NONE)
        self.period_var.set('daily')
        self.bars_entry.delete(0, tk.END)
        self.bars_entry.insert(0, "200")
        self.status_label.config(text="已恢复默认参数", foreground='#4ecdc4')
    
    def start_analysis(self):
        """开始分析"""
        if not FINPLOT_AVAILABLE:
            messagebox.showerror("错误", "finplot 未安装！\n请运行: pip install finplot")
            return
        
        code = self.code_entry.get().strip()
        period = self.period_var.get()
        
        try:
            bars = int(self.bars_entry.get().strip())
        except ValueError:
            bars = 200
        
        if not code:
            messagebox.showerror("错误", "请输入股票代码！")
            return
        
        # 获取参数值
        fenxing_window = self.fenxing_window_var.get()
        min_bi_count = self.min_bi_count_var.get()
        seg_feature_window = self.seg_feature_window_var.get()
        seg_min_count = self.seg_min_count_var.get()
        zs_span = self.zs_span_var.get()
        zs_step_formed = self.zs_step_formed_var.get()
        zs_step_none = self.zs_step_none_var.get()
        
        # 禁用按钮
        self.analyze_btn.config(state=tk.DISABLED)
        self.status_label.config(text="正在加载数据...")
        self.root.update()
        
        # 在新线程中执行分析
        thread = threading.Thread(target=self._do_analysis, 
                                  args=(code, period, bars, fenxing_window, min_bi_count,
                                        seg_feature_window, seg_min_count,
                                        zs_span, zs_step_formed, zs_step_none))
        thread.daemon = True
        thread.start()
    
    def _do_analysis(self, code: str, period: str, bars: int, fenxing_window: int, min_bi_count: int,
                     seg_feature_window: int, seg_min_count: int,
                     zs_span: int, zs_step_formed: int, zs_step_none: int):
        """执行分析（在后台线程中）"""
        try:
            self.root.after(0, lambda: self.status_label.config(text="正在从数据库加载数据..."))
            
            # 根据周期加载数据
            if period == 'daily':
                df = load_stock_data_from_db(code, bars)
                period_name = "日线"
            else:
                # 分钟线从kline_5min加载并聚合
                # 限制分钟线的K线数，避免内存问题
                max_minute_bars = min(bars, 150)  # 分钟线最多150根
                print(f"[DEBUG] 加载{period}数据，请求{bars}根，实际加载{max_minute_bars}根")
                df = self._load_minute_data(code, period, max_minute_bars)
                period_names = {'5min': '5分钟', '15min': '15分钟', '30min': '30分钟', '60min': '60分钟'}
                period_name = period_names.get(period, period)
            
            if df.empty:
                self.root.after(0, lambda: self._on_analysis_error("未找到数据！"))
                return
            
            self.current_df = df
            self.current_code = code
            self.current_period_name = period_name
            
            self.root.after(0, lambda: self.status_label.config(text="正在计算缠论结构..."))
            
            # 使用界面参数计算
            bi_points = find_bi_points(df, window=fenxing_window)
            segments = find_segments_by_feature_sequence(bi_points, min_bi_count=min_bi_count)
            zs_list = get_bi_zhongshu_list(bi_points, span=zs_span, 
                                           step_formed=zs_step_formed, 
                                           step_none=zs_step_none)
            
            self.bi_points = bi_points
            self.segments = segments
            self.zs_list = zs_list
            
            self.root.after(0, lambda: self.status_label.config(text="正在计算评分..."))
            scores = calculate_all_scores_v3(df, bi_points, segments)
            self.scores = scores
            
            self.root.after(0, lambda: self._on_analysis_complete(code, period_name, len(df), 
                                                                  len(bi_points), len(segments), 
                                                                  len(zs_list), scores))
            
        except Exception as e:
            import traceback
            print(f"[ERROR] 分析失败: {e}")
            traceback.print_exc()
            self.root.after(0, lambda: self._on_analysis_error(str(e)))
    
    def _load_minute_data(self, code: str, period: str, bars: int) -> pd.DataFrame:
        """加载分钟线数据（从5分钟数据聚合）"""
        db_path = get_db_path()
        
        try:
            print(f"[DEBUG] _load_minute_data: code={code}, period={period}, bars={bars}")
            conn = duckdb.connect(db_path)
            
            # 标准化股票代码
            code_lower = code.lower()
            if code_lower.startswith('sh') or code_lower.startswith('sz') or code_lower.startswith('bj'):
                db_code = code_lower
            else:
                if code_lower.startswith('6') or code_lower.startswith('5'):
                    db_code = 'sh' + code_lower
                else:
                    db_code = 'sz' + code_lower
            
            print(f"[DEBUG] 数据库代码: {db_code}")
            
            # 根据周期确定聚合倍数
            agg_map = {'5min': 1, '15min': 3, '30min': 6, '60min': 12}
            agg_count = agg_map.get(period, 1)
            
            # 计算需要读取的5分钟数据条数
            need_bars = bars * agg_count
            print(f"[DEBUG] 聚合倍数={agg_count}, 需要读取{need_bars}条5分钟数据")
            
            query = """
                SELECT trade_date, minute_time, open, high, low, close, volume, amount
                FROM kline_5min
                WHERE code = ?
                ORDER BY minute_time DESC
                LIMIT ?
            """
            df = conn.execute(query, [db_code, need_bars]).fetchdf()
            conn.close()
            
            print(f"[DEBUG] 从数据库读取到{len(df)}条数据")
            
            if df.empty:
                print("[DEBUG] 数据为空！")
                return pd.DataFrame()
            
            # 按时间排序
            df = df.sort_values("minute_time").reset_index(drop=True)
            print(f"[DEBUG] 排序后数据条数: {len(df)}")
            
            # 聚合数据
            if agg_count > 1:
                print(f"[DEBUG] 开始聚合数据...")
                df = self._aggregate_kline(df, agg_count)
                print(f"[DEBUG] 聚合后数据条数: {len(df)}")
            
            # 只取最后bars条
            df = df.tail(bars).reset_index(drop=True)
            print(f"[DEBUG] 最终数据条数: {len(df)}")
            print(f"[DEBUG] 当前列: {df.columns.tolist()}")
            
            # 处理列名：删除原始的trade_date列，将minute_time重命名为trade_date
            if 'trade_date' in df.columns and 'minute_time' in df.columns:
                df = df.drop(columns=['trade_date'])
                df = df.rename(columns={'minute_time': 'trade_date'})
            elif 'minute_time' in df.columns:
                df = df.rename(columns={'minute_time': 'trade_date'})
            
            print(f"[DEBUG] 重命名后列: {df.columns.tolist()}")
            
            return df
            
        except Exception as e:
            print(f"[ERROR] 加载分钟数据失败: {e}")
            import traceback
            traceback.print_exc()
            return pd.DataFrame()
    
    def _aggregate_kline(self, df: pd.DataFrame, agg_count: int) -> pd.DataFrame:
        """聚合K线数据"""
        result = []
        
        # 确保数据条数是agg_count的整数倍（去掉多余的数据）
        valid_len = (len(df) // agg_count) * agg_count
        if valid_len == 0:
            return pd.DataFrame()
        
        df = df.iloc[:valid_len]
        
        for i in range(0, len(df), agg_count):
            chunk = df.iloc[i:i + agg_count]
            if len(chunk) < agg_count:
                break
            
            result.append({
                'minute_time': chunk.iloc[-1]['minute_time'],
                'open': chunk.iloc[0]['open'],
                'high': chunk['high'].max(),
                'low': chunk['low'].min(),
                'close': chunk.iloc[-1]['close'],
                'volume': chunk['volume'].sum(),
                'amount': chunk['amount'].sum()
            })
        
        return pd.DataFrame(result)
    
    def _on_analysis_complete(self, code: str, period_name: str, data_count: int, 
                              bi_count: int, seg_count: int, zs_count: int, 
                              scores: Dict):
        """分析完成回调"""
        self.analyze_btn.config(state=tk.NORMAL)
        self.status_label.config(text="分析完成！", foreground='#4ecdc4')
        
        total = scores['total'][-1]
        if total >= 90:
            rating = "S级(极强)"
        elif total >= 75:
            rating = "A级(强势)"
        elif total >= 60:
            rating = "B级(一般)"
        elif total >= 45:
            rating = "C级(震荡)"
        elif total >= 30:
            rating = "D级(弱势)"
        else:
            rating = "E级(极弱)"
        
        result = f"""股票代码: {code}
分析周期: {period_name}
数据条数: {data_count}

缠论结构:
  • 笔端点: {bi_count} 个
  • 线段: {seg_count} 条
  • 笔中枢: {zs_count} 个

评分结果:
  • 笔结构分: {scores['bi_raw'][-1]:.1f} / 100
  • 线段结构分: {scores['seg_raw'][-1]:.1f} / 100
  • 总分: {scores['total'][-1]:.1f} / 110
  • 评级: {rating}

参数设置:
  • 分型窗口: {self.fenxing_window_var.get()}
  • 最小笔数: {self.min_bi_count_var.get()}
  • 中枢跨度: {self.zs_span_var.get()}
  • 形成后步进: {self.zs_step_formed_var.get()}
  • 未形成步进: {self.zs_step_none_var.get()}"""
        
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(tk.END, result)
        
        # 打开 finplot 图表
        self._open_finplot_chart()
    
    def _on_analysis_error(self, error_msg: str):
        """分析错误回调"""
        self.analyze_btn.config(state=tk.NORMAL)
        self.status_label.config(text="分析失败", foreground='#ff6b6b')
        
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(tk.END, f"错误: {error_msg}")
        
        messagebox.showerror("错误", f"分析失败: {error_msg}")
    
    def _open_finplot_chart(self):
        """使用 finplot 打开K线图"""
        if not FINPLOT_AVAILABLE:
            return
        
        df = self.current_df
        bi_points = self.bi_points
        segments = self.segments
        zs_list = self.zs_list
        scores = self.scores
        
        # 准备 finplot 数据
        df_plot = df.copy()
        print(f"[DEBUG] _open_finplot_chart: df_plot列={df_plot.columns.tolist()}")
        
        # 处理时间列（兼容日线和分钟线）
        if 'trade_date' in df_plot.columns:
            print(f"[DEBUG] 使用trade_date列创建datetime")
            df_plot['datetime'] = pd.to_datetime(df_plot['trade_date'])
        elif 'minute_time' in df_plot.columns:
            print(f"[DEBUG] 使用minute_time列创建datetime")
            df_plot['datetime'] = pd.to_datetime(df_plot['minute_time'])
        else:
            print(f"[ERROR] 找不到时间列！可用列: {df_plot.columns.tolist()}")
        df_plot = df_plot.rename(columns={
            'open': 'Open',
            'high': 'High',
            'low': 'Low',
            'close': 'Close',
            'volume': 'Volume'
        })
        df_plot = df_plot.set_index('datetime')
        
        # 添加评分数据
        df_plot['bi_score'] = scores['bi_raw']
        df_plot['seg_score'] = scores['seg_raw']
        df_plot['total_score'] = scores['total']
        
        # 创建双图布局
        ax = fplt.create_plot(f"缠论评分 - {self.current_code} {self.current_period_name} K线图", 
                             init_zoom_periods=100, 
                             maximize=False, 
                             rows=2)
        
        # 主图：K线
        fplt.candlestick_ochl(df_plot[['Open', 'Close', 'High', 'Low']], ax=ax[0])
        
        # 绘制笔（白色线）- v4.1改为白色
        for i in range(len(bi_points) - 1):
            x1, y1, t1 = bi_points[i]
            x2, y2, t2 = bi_points[i+1]
            time1 = df_plot.index[x1]
            time2 = df_plot.index[x2]
            fplt.add_line((time1, y1), (time2, y2), color='#ffffff', width=2, ax=ax[0])
        
        # 绘制线段（黄色线）
        for seg in segments:
            x1, x2, y1, y2, direction = seg
            time1 = df_plot.index[x1]
            time2 = df_plot.index[x2]
            fplt.add_line((time1, y1), (time2, y2), color='#ffff00', width=3, ax=ax[0])
        
        # 绘制笔中枢（橙色框）
        for zs in zs_list:
            xs, xe, zl, zh = zs
            time_start = df_plot.index[xs]
            time_end = df_plot.index[xe]
            fplt.add_line((time_start, zl), (time_end, zl), color='#ffaa00', width=1, ax=ax[0])
            fplt.add_line((time_start, zh), (time_end, zh), color='#ffaa00', width=1, ax=ax[0])
        
        # 副图：评分曲线
        fplt.plot(df_plot['bi_score'], color='#0088ff', width=2, ax=ax[1], label='笔结构分(0-100)')
        fplt.plot(df_plot['seg_score'], color='#ffff00', width=2, ax=ax[1], label='线段结构分(0-100)')
        fplt.plot(df_plot['total_score'], color='#ff2222', width=3, ax=ax[1], label='总分(0-110)')
        
        # 添加参考线
        fplt.add_line((df_plot.index[0], 80), (df_plot.index[-1], 80), 
                      color='#ff6666', width=1, style='--', ax=ax[1])
        fplt.add_line((df_plot.index[0], 50), (df_plot.index[-1], 50), 
                      color='white', width=1, style='--', ax=ax[1])
        fplt.add_line((df_plot.index[0], 30), (df_plot.index[-1], 30), 
                      color='#66ff66', width=1, style='--', ax=ax[1])
        
        # 十字光标信息
        def crosshair_info(x, y, ax):
            if x not in df_plot.index:
                return ""
            row = df_plot.loc[x]
            return (f"{x.strftime('%Y-%m-%d')} "
                    f"O:{row['Open']:.2f} H:{row['High']:.2f} L:{row['Low']:.2f} C:{row['Close']:.2f} | "
                    f"笔:{row['bi_score']:.0f} 线段:{row['seg_score']:.0f} 总分:{row['total_score']:.0f}")
        
        fplt.add_crosshair_info(crosshair_info, ax=ax[0])
        
        # 显示图表
        fplt.show()


# ============================================
# 主程序入口
# ============================================

def main():
    """主程序入口"""
    if not FINPLOT_AVAILABLE:
        print("\n错误: finplot 未安装！")
        print("请运行以下命令安装: pip install finplot")
        sys.exit(1)
    
    root = tk.Tk()
    app = ChanlunScoreApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
