"""
zspf_3.py - 缠论中枢结构评分系统 v3.0
基于 DeepSeek 缠论中枢结构量化评估方案实现

功能：
1. 从 DuckDB 数据库读取股票日线数据（OHLCV）和 MACD 指标
2. 实时计算笔、线段、中枢
3. 五维评分（笔方向、线段方向、中枢位置、MACD背离、量能配合）
4. 总分范围 -100~+100，0轴为多空分界线
5. 交互式菜单，支持输入任意股票代码
6. 双图显示：主图（K线+笔+线段+中枢）+ 副图（评分曲线）

作者：AI Assistant
日期：2026-03-29
版本：v3.0
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import matplotlib.gridspec as gridspec
import os
import sys
import duckdb
from typing import List, Tuple, Optional, Dict
from datetime import datetime, timedelta

# 设置matplotlib支持中文显示
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题

# ============================================
# 核心可调参数
# ============================================
FENXING_WINDOW = 2  # 分型窗口大小：确认分型所需的左右K线数量
MIN_BI_COUNT = 4    # 最小笔数：进入线段识别所需的最低笔端点数量

# 中枢识别参数（笔中枢）
ZHONGSHU_SPAN = 5   # 中枢时间跨度：三笔时间跨度必须大于此值（单位：K线根数）
ZHONGSHU_STEP_FORMED = 6   # 形成中枢后的步进：跳过已用的三笔（6个端点）
ZHONGSHU_STEP_NONE = 2     # 未形成中枢时的步进：检查下一组三笔（2个端点）

# 中枢质量过滤参数
ZHONGSHU_TREND_THRESHOLD = 1.0    # 趋势强度阈值，超过此值认为是强趋势（不形成中枢）
ZHONGSHU_MIN_OVERLAP_RATIO = 0.25  # 最小重叠区占比，低于此值认为是顺势调整（不形成中枢）
ENABLE_TREND_FILTER = True         # 是否启用趋势过滤

# 绘制开关
DRAW_BI = True               # 是否绘制笔（蓝色线）
DRAW_SEGMENT = True          # 是否绘制线段（黄色线）
DRAW_BI_ZHONGSHU = True      # 是否绘制笔中枢（橙色框）
DRAW_SEGMENT_ZHONGSHU = False # 是否绘制线段中枢（紫色框）

# 评分权重配置
SCORE_WEIGHTS = {
    'bi': 0.25,      # 笔方向评分权重
    'segment': 0.25, # 线段方向评分权重
    'zs': 0.25,      # 中枢位置评分权重
    'macd': 0.15,    # MACD背离评分权重
    'volume': 0.10   # 量能配合评分权重
}

# 数据库路径
DB_PATH = 'd:/myproject/mytrade/data/database/finance_data.duckdb'

# ============================================
# 数据库操作函数
# ============================================

def get_db_connection() -> Optional[duckdb.DuckDBPyConnection]:
    """获取数据库连接"""
    try:
        conn = duckdb.connect(DB_PATH)
        return conn
    except Exception as e:
        print(f"数据库连接失败: {e}")
        return None


def load_stock_data_from_db(code: str, days: int = 200) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    从数据库加载股票数据
    
    Args:
        code: 股票代码（如 '600011' 或 'sh600011'）
        days: 加载最近多少天的数据
    
    Returns:
        (kline_df, macd_df): K线数据DataFrame和MACD指标DataFrame
    """
    conn = get_db_connection()
    if conn is None:
        return pd.DataFrame(), pd.DataFrame()
    
    try:
        # 标准化股票代码格式
        code_lower = code.lower()
        if code_lower.startswith('sh') or code_lower.startswith('sz') or code_lower.startswith('bj'):
            db_code = code_lower
            pure_code = code_lower[2:]
            market = code_lower[:2].upper()
        else:
            # 6位数字代码，根据首字符判断市场
            if code_lower.startswith('6') or code_lower.startswith('5'):
                db_code = 'sh' + code_lower
                market = 'SH'
            else:
                db_code = 'sz' + code_lower
                market = 'SZ'
            pure_code = code_lower
        
        # 1. 从 kline_daily 表读取K线数据
        kline_sql = """
            SELECT trade_date, open, high, low, close, volume, amount
            FROM kline_daily
            WHERE code = ?
            ORDER BY trade_date DESC
            LIMIT ?
        """
        kline_result = conn.execute(kline_sql, [db_code, days]).fetchall()
        
        if not kline_result:
            print(f"未找到股票 {code} 的K线数据")
            return pd.DataFrame(), pd.DataFrame()
        
        # 转换为DataFrame并反转顺序（按时间正序）
        kline_df = pd.DataFrame(kline_result, 
                                columns=['trade_date', 'open', 'high', 'low', 'close', 'volume', 'amount'])
        kline_df = kline_df.iloc[::-1].reset_index(drop=True)
        kline_df['code'] = code
        
        # 2. 从 stock_rise 表读取MACD指标
        macd_sql = """
            SELECT trade_date, macd, dif, short_rise, long_rise
            FROM stock_rise
            WHERE market = ? AND code = ?
            ORDER BY trade_date DESC
            LIMIT ?
        """
        macd_result = conn.execute(macd_sql, [market, pure_code, days]).fetchall()
        
        macd_df = pd.DataFrame()
        if macd_result:
            macd_df = pd.DataFrame(macd_result,
                                   columns=['trade_date', 'macd', 'dif', 'short_rise', 'long_rise'])
            macd_df = macd_df.iloc[::-1].reset_index(drop=True)
        else:
            print(f"警告：未找到股票 {code} 的MACD指标数据")
        
        conn.close()
        
        print(f"成功加载 {code} 的 {len(kline_df)} 条K线数据")
        if not macd_df.empty:
            print(f"成功加载 {code} 的 {len(macd_df)} 条MACD指标数据")
        
        return kline_df, macd_df
        
    except Exception as e:
        print(f"加载股票数据失败: {e}")
        import traceback
        traceback.print_exc()
        conn.close()
        return pd.DataFrame(), pd.DataFrame()


# ============================================
# 缠论核心计算函数（基于chanlun2_1.py）
# ============================================

def find_bi_points(df: pd.DataFrame, window: int = FENXING_WINDOW) -> List[Tuple]:
    """找笔的端点（顶底分型交替）"""
    high = df['high'].values
    low = df['low'].values
    n = len(high)
    
    peaks = []
    valleys = []
    
    for i in range(window, n - window):
        # 顶分型：最高价是前后window根K线范围内的最大值
        if high[i] == max(high[i-window:i+window+1]):
            peaks.append((i, high[i]))
        # 底分型：最低价是前后window根K线范围内的最小值
        if low[i] == min(low[i-window:i+window+1]):
            valleys.append((i, low[i]))
    
    # 合并排序
    points = []
    for p in peaks:
        points.append((p[0], p[1], 'top'))
    for v in valleys:
        points.append((v[0], v[1], 'bottom'))
    points.sort(key=lambda x: x[0])
    
    # 过滤：交替顶底
    filtered = []
    for p in points:
        if not filtered:
            filtered.append(p)
        elif p[2] != filtered[-1][2]:
            filtered.append(p)
    
    return filtered


def find_temporary_bi(bi_points: List, df: pd.DataFrame) -> Optional[Tuple]:
    """查找临时笔（未完成笔）"""
    if len(bi_points) == 0:
        return None
    
    high = df['high'].values
    low = df['low'].values
    n = len(high)
    
    last_bi = bi_points[-1]
    last_idx, last_price, last_type = last_bi
    temp_window = 2
    
    if last_type == 'bottom':
        # 最后一个端点是底，查找后面的顶分型
        for i in range(last_idx + temp_window, n - temp_window):
            if high[i] == max(high[i-temp_window:i+temp_window+1]):
                return (last_idx, i, last_price, high[i], 'up')
    else:
        # 最后一个端点是顶，查找后面的底分型
        for i in range(last_idx + temp_window, n - temp_window):
            if low[i] == min(low[i-temp_window:i+temp_window+1]):
                return (last_idx, i, last_price, low[i], 'down')
    
    return None


def find_segments_by_feature_sequence(bi_points: List, 
                                       min_bi_count: int = MIN_BI_COUNT) -> List[Tuple]:
    """基于特征序列分型的线段识别"""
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
        
        is_feature_point = False
        if seg_start_type == 'bottom' and curr_type == 'top':
            is_feature_point = True
        elif seg_start_type == 'top' and curr_type == 'bottom':
            is_feature_point = True
        
        if is_feature_point:
            if feature_seq:
                last_idx, last_price = feature_seq[-1]
                if seg_start_type == 'bottom':
                    if curr_price > last_price:
                        feature_seq[-1] = (curr_idx, curr_price)
                else:
                    if curr_price < last_price:
                        feature_seq[-1] = (curr_idx, curr_price)
            
            feature_seq.append((curr_idx, curr_price))
            
            if len(feature_seq) >= 3:
                f1 = feature_seq[-3]
                f2 = feature_seq[-2]
                f3 = feature_seq[-1]
                
                if seg_start_type == 'bottom':
                    if f2[1] >= f1[1] or f2[1] >= f3[1]:
                        end_idx = f2[0]
                        end_price = f2[1]
                        segments.append((bi_points[seg_start_idx][0], end_idx, 
                                         seg_start_price, end_price, 'up'))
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


def is_valid_zhongshu_by_quality(low1: float, high1: float, 
                                  low2: float, high2: float, 
                                  low3: float, high3: float) -> bool:
    """判断三笔是否构成有效的震荡中枢"""
    zs_low = max(low1, low2, low3)
    zs_high = min(high1, high2, high3)
    
    if zs_high <= zs_low:
        return False
    
    mid1 = (low1 + high1) / 2
    mid3 = (low3 + high3) / 2
    trend_strength = abs(mid3 - mid1) / (zs_high - zs_low + 1e-9)
    
    if trend_strength > ZHONGSHU_TREND_THRESHOLD:
        return False
    
    overlap_height = zs_high - zs_low
    total_height = max(high1, high2, high3) - min(low1, low2, low3)
    overlap_ratio = overlap_height / (total_height + 1e-9)
    
    if overlap_ratio < ZHONGSHU_MIN_OVERLAP_RATIO:
        return False
    
    return True


def get_bi_zhongshu_list(bi_points: List, 
                          span: int = ZHONGSHU_SPAN) -> List[Tuple]:
    """提取笔中枢列表"""
    zs_list = []
    if len(bi_points) < 6:
        return zs_list
    
    i = 0
    last_end = -1
    
    while i <= len(bi_points) - 6:
        p0, p1, p2, p3 = bi_points[i:i+4]
        
        def get_bi_low_high(a, b):
            if a[2] == 'bottom':
                return a[1], b[1]
            else:
                return b[1], a[1]
        
        l1, h1 = get_bi_low_high(p0, p1)
        l2, h2 = get_bi_low_high(p1, p2)
        l3, h3 = get_bi_low_high(p2, p3)
        
        zl = max(l1, l2, l3)
        zh = min(h1, h2, h3)
        xs = p0[0]
        xe = p3[0]
        
        valid = (zh > zl) and (xe - xs > span)
        if ENABLE_TREND_FILTER:
            valid = valid and is_valid_zhongshu_by_quality(l1, h1, l2, h2, l3, h3)
        
        if valid and xs > last_end:
            zs_list.append((xs, xe, zl, zh))
            last_end = xe
            i += ZHONGSHU_STEP_FORMED
        else:
            i += ZHONGSHU_STEP_NONE
    
    return zs_list


# ============================================
# V3版评分计算函数（基于笔和线段结构）
# ============================================

def calculate_price_position_score(current_price: float, highest: float, lowest: float) -> int:
    """
    计算当前价格位置评分（0-30分）
    
    Args:
        current_price: 当前价格
        highest: 前面端点的最高点
        lowest: 前面端点的最低点
    
    Returns:
        位置评分：突破最高(30)、中高位(20)、中低位(10)、跌破最低(0)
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
    计算笔结构评分（0-60分）
    
    基于最近4个端点（H2, L2, H1, L1）的结构关系 + 当前价格位置
    
    结构评分：
    - A1: H1>H2 且 L1>=L2 (上升通道) -> 70分
    - A2: H1>H2 且 L1<L2 (扩散上升) -> 50分
    - B1: H1<=H2 且 L1>=L2 (收敛形态) -> 30分
    - B2: H1<=H2 且 L1<=L2 (下降通道) -> 0分
    
    位置评分（0-30分）：基于当前价格与前面4个端点的最高/最低点比较
    
    最终分 = (结构评分 + 位置评分) * 0.6
    """
    score = np.zeros(n)
    
    if len(bi_points) < 4:
        return score
    
    # 遍历每个K线位置
    for i in range(n):
        # 找到当前K线所处的笔
        current_bi_idx = -1
        for j in range(len(bi_points) - 1):
            if bi_points[j][0] <= i <= bi_points[j+1][0]:
                current_bi_idx = j
                break
        
        if current_bi_idx < 3:  # 需要至少4个端点
            continue
        
        # 获取最近4个端点
        p0, p1, p2, p3 = bi_points[current_bi_idx-3:current_bi_idx+1]
        
        # 确定H1, L1, H2, L2
        # 端点类型：'top' 或 'bottom'
        if p3[2] == 'top':
            H1, L1 = p3[1], p2[1]
        else:
            H1, L1 = p2[1], p3[1]
        
        if p1[2] == 'top':
            H2, L2 = p1[1], p0[1]
        else:
            H2, L2 = p0[1], p1[1]
        
        # 计算结构评分
        if H1 > H2 and L1 >= L2:
            structure_score = 70  # A1: 上升通道
        elif H1 > H2 and L1 < L2:
            structure_score = 50  # A2: 扩散上升
        elif H1 <= H2 and L1 >= L2:
            structure_score = 30  # B1: 收敛形态
        else:
            structure_score = 0   # B2: 下降通道
        
        # 计算位置评分
        highest = max(H1, H2)
        lowest = min(L1, L2)
        position_score = calculate_price_position_score(close[i], highest, lowest)
        
        # 最终评分
        total_internal = structure_score + position_score
        score[i] = total_internal * 0.6
    
    return score


def get_segment_weight(segment_count: int) -> float:
    """
    根据线段数量返回权重系数
    
    4条及以上: 0.5
    3条: 0.4
    2条: 0.35
    1条: 0.2
    0条: 0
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
    计算线段结构评分（0-50分）
    
    基于线段数量和最近端点的结构关系 + 当前价格位置
    
    权重系数：
    - 4条及以上: 0.5
    - 3条: 0.4
    - 2条: 0.35
    - 1条: 0.2
    - 0条: 0
    
    结构评分（内部100分制）：
    - 3条及以上线段：看最近3个端点
    - 2条线段：看N型结构
    - 1条向上线段：看是否突破前高
    - 1条向下线段：看是否创新低
    
    最终分 = (结构评分 + 位置评分) * 权重系数
    """
    score = np.zeros(n)
    segment_count = len(segments)
    
    if segment_count == 0:
        return score
    
    weight = get_segment_weight(segment_count)
    
    # 遍历每个K线位置
    for i in range(n):
        # 找到当前K线所处的线段
        current_seg_idx = -1
        for j in range(len(segments)):
            if segments[j][0] <= i <= segments[j][1]:
                current_seg_idx = j
                break
        
        if current_seg_idx < 0:
            continue
        
        # 获取当前线段
        curr_seg = segments[current_seg_idx]
        curr_direction = curr_seg[4]
        
        # 计算结构评分
        structure_score = 0
        
        if segment_count >= 3 and current_seg_idx >= 2:
            # 有3条及以上线段，看最近3个端点
            seg0 = segments[current_seg_idx-2]
            seg1 = segments[current_seg_idx-1]
            seg2 = segments[current_seg_idx]
            
            # 提取端点价格
            h_prev = max(seg0[2], seg0[3])  # 前一段的高
            l_prev = min(seg0[2], seg0[3])  # 前一段的低
            h_recent = max(seg1[2], seg1[3])  # 最近一段的高
            l_recent = min(seg1[2], seg1[3])  # 最近一段的低
            
            # 判断N型结构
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
            # 有2条线段
            seg0 = segments[current_seg_idx-1]
            seg1 = segments[current_seg_idx]
            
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
            # 只有1条线段
            seg = segments[current_seg_idx]
            h_seg = max(seg[2], seg[3])
            l_seg = min(seg[2], seg[3])
            
            if curr_direction == 'up':
                if close[i] > seg[2]:  # 突破起点
                    structure_score = 70
                elif close[i] > l_seg:
                    structure_score = 50
                else:
                    structure_score = 10
            else:
                if close[i] < seg[3]:  # 跌破终点
                    structure_score = 0
                elif close[i] > seg[2]:
                    structure_score = 40
                else:
                    structure_score = 20
        
        # 计算位置评分
        if segment_count >= 2 and current_seg_idx >= 1:
            # 使用前面线段的高低点
            highest = max(segments[current_seg_idx-1][2], segments[current_seg_idx-1][3])
            lowest = min(segments[current_seg_idx-1][2], segments[current_seg_idx-1][3])
        elif segment_count >= 1:
            highest = max(segments[0][2], segments[0][3])
            lowest = min(segments[0][2], segments[0][3])
        else:
            highest = lowest = close[i]
        
        position_score = calculate_price_position_score(close[i], highest, lowest)
        
        # 最终评分
        total_internal = structure_score + position_score
        score[i] = total_internal * weight
    
    return score


def calculate_all_scores_v3(df: pd.DataFrame, bi_points: List, 
                            segments: List) -> Dict[str, np.ndarray]:
    """
    V3版评分计算
    
    只计算笔结构评分和线段结构评分
    总分 = 笔结构分 + 线段结构分（范围：0 ~ 110分）
    
    Returns:
        包含各项评分的字典
        - bi_raw: 笔结构内部评分（0-100分，未加权）
        - seg_raw: 线段结构内部评分（0-100分，未加权）
        - bi: 笔结构最终评分（0-60分，已加权）
        - segment: 线段结构最终评分（0-50分，已加权）
        - total: 总分（0-110分）
    """
    n = len(df)
    close = df['close'].values
    
    # 计算笔结构评分（内部0-100分，加权后0-60分）
    score_bi_weighted = calculate_bi_structure_score(bi_points, close, n)
    # 反推出内部评分（除以权重0.6）
    score_bi_raw = score_bi_weighted / 0.6
    
    # 计算线段结构评分（内部0-100分，加权后0-50分）
    score_seg_weighted = calculate_segment_structure_score(segments, close, n)
    # 反推出内部评分（需要逐个计算，因为权重不同）
    segment_count = len(segments)
    weight = get_segment_weight(segment_count)
    if weight > 0:
        score_seg_raw = score_seg_weighted / weight
    else:
        score_seg_raw = np.zeros(n)
    
    # 计算总分
    total_score = score_bi_weighted + score_seg_weighted
    
    return {
        'total': total_score,
        'bi': score_bi_weighted,      # 加权后的笔评分（0-60）
        'segment': score_seg_weighted, # 加权后的线段评分（0-50）
        'bi_raw': score_bi_raw,       # 内部笔评分（0-100）
        'seg_raw': score_seg_raw      # 内部线段评分（0-100）
    }


# ============================================
# 绘图函数
# ============================================

def plot_candlestick(ax, df: pd.DataFrame, width: float = 0.6):
    """绘制K线蜡烛图"""
    for i in range(len(df)):
        open_price = df['open'].iloc[i]
        high_price = df['high'].iloc[i]
        low_price = df['low'].iloc[i]
        close_price = df['close'].iloc[i]
        
        # 确定颜色：涨为红色，跌为绿色
        if close_price >= open_price:
            color = '#ff4444'
            edge_color = '#ff4444'
        else:
            color = '#00cc66'
            edge_color = '#00cc66'
        
        # 绘制实体
        height = abs(close_price - open_price)
        if height < 0.001:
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
        
        # 绘制影线
        ax.plot([i, i], [low_price, high_price], 
                color=edge_color, linewidth=0.8, zorder=1)


def draw_bi_zhongshu(ax, bi_points: List):
    """绘制笔中枢"""
    zs_list = get_bi_zhongshu_list(bi_points)
    for idx, (s, e, zl, zh) in enumerate(zs_list):
        rect = patches.Rectangle((s, zl), e-s, zh-zl,
                                 edgecolor='#ffaa00', facecolor='#ffaa00', 
                                 alpha=0.3, lw=2, zorder=0)
        ax.add_patch(rect)
        ax.text((s+e)/2, zh, f'中枢{idx+1}', 
                color='white', fontsize=9, ha='center', zorder=5)
    return zs_list


def draw_chart_with_score(ax_main, ax_sub, df: pd.DataFrame, 
                          bi_points: List, segments: List, zs_list: List,
                          scores: Dict[str, np.ndarray], 
                          temp_bi: Optional[Tuple], stock_code: str):
    """
    绘制主图（K线+笔+线段+中枢）和副图（评分曲线）
    V3版：只显示笔结构分、线段结构分、总分
    """
    # ========== 主图绘制 ==========
    plot_candlestick(ax_main, df)
    
    # 绘制笔（蓝色线）
    if DRAW_BI:
        for i in range(len(bi_points) - 1):
            x1, y1, t1 = bi_points[i]
            x2, y2, t2 = bi_points[i+1]
            ax_main.plot([x1, x2], [y1, y2], 
                        color='#0080ff', linewidth=2, zorder=3)
            ax_main.scatter(x1, y1, c='red' if t1=='top' else 'green', 
                           s=40, zorder=4, edgecolors='white', linewidths=0.5)
            ax_main.scatter(x2, y2, c='red' if t2=='top' else 'green', 
                           s=40, zorder=4, edgecolors='white', linewidths=0.5)
        
        # 绘制临时笔
        if temp_bi:
            x1, x2, y1, y2, bi_type = temp_bi
            ax_main.plot([x1, x2], [y1, y2], 
                        color='#0080ff', linewidth=2, zorder=3)
            end_type = 'top' if bi_type == 'up' else 'bottom'
            ax_main.scatter(x2, y2, c='red' if end_type=='top' else 'green', 
                           s=40, zorder=4, edgecolors='white', linewidths=0.5)
    
    # 绘制线段（黄色线）
    if DRAW_SEGMENT:
        for seg in segments:
            x1, x2, y1, y2, direction = seg
            ax_main.plot([x1, x2], [y1, y2], 
                        color='#ffff00', linewidth=3, zorder=5)
            ax_main.scatter([x1, x2], [y1, y2], c='orange', 
                           s=80, zorder=6, edgecolors='white', linewidths=1)
    
    # 绘制笔中枢
    if DRAW_BI_ZHONGSHU:
        draw_bi_zhongshu(ax_main, bi_points)
    
    # 设置主图属性
    ax_main.set_title(f'缠论分析 - {stock_code} - 蓝线:笔 | 黄线:线段 | 橙框:笔中枢', 
                     fontsize=14, color='white')
    ax_main.set_xlabel('K线序号', fontsize=12, color='white')
    ax_main.set_ylabel('价格', fontsize=12, color='white')
    ax_main.tick_params(colors='white')
    ax_main.grid(True, alpha=0.2, color='gray')
    
    price_range = df['high'].max() - df['low'].min()
    ax_main.set_ylim(df['low'].min() - price_range*0.05, 
                     df['high'].max() + price_range*0.05)
    
    # ========== 副图绘制（评分曲线） ==========
    x_vals = np.arange(len(df))
    
    # 绘制笔结构内部评分（蓝色，100分制）
    ax_sub.plot(x_vals, scores['bi_raw'], color='#0088ff', linewidth=2, 
                label='笔结构分 (0-100)', alpha=0.8)
    
    # 绘制线段结构内部评分（黄色，100分制）
    ax_sub.plot(x_vals, scores['seg_raw'], color='#ffff00', linewidth=2, 
                label='线段结构分 (0-100)', alpha=0.8)
    
    # 绘制总分（粗红线，0-110分）
    ax_sub.plot(x_vals, scores['total'], color='#ff2222', linewidth=4, 
                label='总分 (0-110)', zorder=10)
    
    # 绘制三条参考线
    ax_sub.axhline(80, color='#ff6666', linestyle='--', linewidth=1.5, alpha=0.7, label='强势线(80)')  # 淡红色
    ax_sub.axhline(50, color='white', linestyle='--', linewidth=1.5, alpha=0.7, label='中线(50)')      # 白色
    ax_sub.axhline(30, color='#66ff66', linestyle='--', linewidth=1.5, alpha=0.7, label='弱势线(30)')  # 淡绿色
    
    # 设置副图属性
    ax_sub.set_ylim(-10, 120)
    ax_sub.set_ylabel('评分', fontsize=10, color='white')
    ax_sub.set_xlabel('K线序号', fontsize=10, color='white')
    ax_sub.tick_params(colors='white')
    ax_sub.grid(True, alpha=0.2, color='gray')
    ax_sub.legend(loc='upper left', fontsize=8, facecolor='black', 
                  edgecolor='white', labelcolor='white')
    ax_sub.set_title('V3版缠论结构评分（笔结构+线段结构）', fontsize=12, color='white')


# ============================================
# 主分析函数
# ============================================

def analyze_and_plot(stock_code: str, days: int = 200):
    """
    分析指定股票并绘制图表
    
    Args:
        stock_code: 股票代码（如 '600011' 或 'sh600011'）
        days: 加载最近多少天的数据
    """
    print(f"\n{'='*60}")
    print(f"开始分析股票: {stock_code}")
    print(f"{'='*60}\n")
    
    # 1. 从数据库加载数据
    kline_df, macd_df = load_stock_data_from_db(stock_code, days)
    
    if kline_df.empty:
        print(f"错误：无法加载股票 {stock_code} 的数据")
        return False
    
    # 2. 计算缠论结构
    print("\n正在计算缠论结构...")
    bi_points = find_bi_points(kline_df)
    print(f"找到 {len(bi_points)} 个笔端点")
    
    segments = find_segments_by_feature_sequence(bi_points)
    print(f"找到 {len(segments)} 条线段")
    
    zs_list = get_bi_zhongshu_list(bi_points)
    print(f"找到 {len(zs_list)} 个笔中枢")
    
    temp_bi = find_temporary_bi(bi_points, kline_df)
    if temp_bi:
        print(f"找到临时笔: 类型={temp_bi[4]}")
    
    # 3. 计算评分（V3版）
    print("\n正在计算V3版评分...")
    scores = calculate_all_scores_v3(kline_df, bi_points, segments)
    print("V3版评分计算完成")
    
    # 4. 绘制图表
    print("\n正在生成图表...")
    fig = plt.figure(figsize=(16, 12), facecolor='black')
    gs = gridspec.GridSpec(2, 1, height_ratios=[3, 1])
    ax_main = plt.subplot(gs[0], facecolor='black')
    ax_sub = plt.subplot(gs[1], facecolor='black', sharex=ax_main)
    
    draw_chart_with_score(ax_main, ax_sub, kline_df, bi_points, segments, 
                          zs_list, scores, temp_bi, stock_code)
    
    plt.tight_layout()
    
    # 保存图表
    output_path = os.path.join(os.path.dirname(__file__), 
                               f'chanlun_score_{stock_code}.png')
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='black')
    print(f"\n图表已保存到: {output_path}")
    
    plt.show()
    
    # 输出评分统计（V3版）
    print(f"\n{'='*60}")
    print(f"V3版评分统计:")
    print(f"{'='*60}")
    print(f"  总分范围: {scores['total'].min():.1f} ~ {scores['total'].max():.1f} (满分110)")
    print(f"  最新总分: {scores['total'][-1]:.1f}")
    print(f"  笔结构分: {scores['bi_raw'][-1]:.1f} (满分100, 内部评分)")
    print(f"  线段结构分: {scores['seg_raw'][-1]:.1f} (满分100, 内部评分)")
    
    # 评级判断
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
    
    print(f"  当前评级: {rating}")
    print(f"{'='*60}\n")
    
    return True


# ============================================
# 交互式菜单
# ============================================

def show_menu():
    """显示交互式菜单"""
    print("\n" + "="*60)
    print("缠论中枢结构评分系统 v3.0")
    print("基于 DeepSeek 缠论中枢结构量化评估方案")
    print("="*60)
    print("\n功能菜单:")
    print("  1. 输入股票代码进行分析")
    print("  2. 使用默认股票代码 (600011)")
    print("  3. 查看数据库中的股票列表")
    print("  4. 退出程序")
    print("="*60)


def get_stock_list():
    """获取数据库中的股票列表"""
    conn = get_db_connection()
    if conn is None:
        return []
    
    try:
        result = conn.execute("""
            SELECT DISTINCT code FROM kline_daily LIMIT 20
        """).fetchall()
        conn.close()
        return [row[0] for row in result]
    except Exception as e:
        print(f"获取股票列表失败: {e}")
        conn.close()
        return []


def main():
    """主函数"""
    while True:
        show_menu()
        choice = input("\n请选择功能 (1-4): ").strip()
        
        if choice == '1':
            # 输入股票代码
            stock_code = input("请输入股票代码 (如 600011 或 sh600011): ").strip()
            if not stock_code:
                print("错误：股票代码不能为空")
                continue
            
            days_input = input("请输入加载天数 (默认200): ").strip()
            days = int(days_input) if days_input.isdigit() else 200
            
            analyze_and_plot(stock_code, days)
            
        elif choice == '2':
            # 使用默认股票代码
            analyze_and_plot('600011', 200)
            
        elif choice == '3':
            # 查看股票列表
            print("\n正在获取股票列表...")
            stock_list = get_stock_list()
            if stock_list:
                print(f"\n数据库中的部分股票代码:")
                for i, code in enumerate(stock_list, 1):
                    print(f"  {i}. {code}")
            else:
                print("无法获取股票列表")
                
        elif choice == '4':
            # 退出
            print("\n感谢使用，再见！")
            break
            
        else:
            print("\n无效的选择，请重新输入")


if __name__ == "__main__":
    main()
