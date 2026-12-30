"""
zspf_4_2.py - 缠论中枢结构评分系统 v4.2 (实时更新版)
基于 zspf_4_1.py 改进，支持参数修改后实时更新图表

核心改进：
1. 图表窗口非阻塞显示，可继续操作主界面
2. 参数修改后点击"更新图表"按钮即可实时重绘
3. 支持在不关闭图表窗口的情况下调整参数并查看效果

作者：AI Assistant
日期：2026-03-29
版本：v4.2
"""

import sys
import os
import numpy as np
import pandas as pd
from typing import List, Tuple, Optional, Dict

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
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import QTimer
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
    print("警告: finplot 或 PyQt5 未安装，请运行: pip install finplot PyQt5")

# 导入数据库配置
try:
    from shared.tdxdata.db_config import get_db_path
except ImportError:
    def get_db_path():
        return 'd:/myproject/mytrade/data/database/finance_data.duckdb'

import duckdb

# ============================================
# 核心可调参数
# ============================================

# 笔识别参数
FENXING_WINDOW = 2
MIN_BI_COUNT = 4

# 中枢识别参数
ZHONGSHU_SPAN = 5
ZHONGSHU_STEP_FORMED = 6
ZHONGSHU_STEP_NONE = 2

# ============================================
# 缠论核心计算函数（与zspf_4_1相同，省略详细注释）
# ============================================

def find_bi_points(df: pd.DataFrame, window: int = FENXING_WINDOW) -> List[Tuple]:
    """找笔的端点"""
    # 【调试输出】
    print(f"  [find_bi_points] 接收到的 window 参数: {window}")
    
    high = df['high'].values
    low = df['low'].values
    n = len(high)
    
    peaks = []
    valleys = []
    
    for i in range(window, n - window):
        if high[i] == max(high[i-window:i+window+1]):
            peaks.append((i, high[i]))
        if low[i] == min(low[i-window:i+window+1]):
            valleys.append((i, low[i]))
    
    points = []
    for p in peaks:
        points.append((p[0], p[1], 'top'))
    for v in valleys:
        points.append((v[0], v[1], 'bottom'))
    points.sort(key=lambda x: x[0])
    
    filtered = []
    for p in points:
        if not filtered:
            filtered.append(p)
        elif p[2] != filtered[-1][2]:
            filtered.append(p)
    
    return filtered


def find_segments_by_feature_sequence(bi_points: List, 
                                       min_bi_count: int = MIN_BI_COUNT,
                                       feature_window: int = 3) -> List[Tuple]:
    """
    基于特征序列分型的线段识别
    
    参数:
        bi_points: 笔端点列表
        min_bi_count: 最小笔数（形成线段所需的最少笔数）
        feature_window: 特征窗口（判断特征序列分型时使用的窗口大小）
    """
    print(f"  [find_segments] 参数: min_bi_count={min_bi_count}, feature_window={feature_window}, 笔端点数量={len(bi_points)}")
    
    if len(bi_points) < min_bi_count:
        print(f"  [find_segments] 笔端点数量不足({len(bi_points)} < {min_bi_count})，返回空")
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
            # 使用特征窗口来更新特征序列
            if feature_seq:
                last_idx, last_price = feature_seq[-1]
                if seg_start_type == 'bottom':
                    # 向上线段：保留更高的点
                    if curr_price > last_price:
                        feature_seq[-1] = (curr_idx, curr_price)
                else:
                    # 向下线段：保留更低的点
                    if curr_price < last_price:
                        feature_seq[-1] = (curr_idx, curr_price)
            
            feature_seq.append((curr_idx, curr_price))
            
            # 当特征序列长度达到 feature_window + 1 时，判断是否可以形成线段
            if len(feature_seq) >= feature_window + 1:
                # 取最后 feature_window + 1 个特征点进行判断
                recent_features = feature_seq[-(feature_window + 1):]
                
                # 检查中间点是否形成分型
                middle_idx = feature_window // 2
                middle = recent_features[middle_idx]
                
                is_valid_pattern = True
                if seg_start_type == 'bottom':
                    # 向上线段：中间点应该是最高点
                    for j in range(len(recent_features)):
                        if j != middle_idx and recent_features[j][1] > middle[1]:
                            is_valid_pattern = False
                            break
                else:
                    # 向下线段：中间点应该是最低点
                    for j in range(len(recent_features)):
                        if j != middle_idx and recent_features[j][1] < middle[1]:
                            is_valid_pattern = False
                            break
                
                if is_valid_pattern:
                    end_idx = middle[0]
                    end_price = middle[1]
                    direction = 'up' if seg_start_type == 'bottom' else 'down'
                    segments.append((bi_points[seg_start_idx][0], end_idx,
                                     seg_start_price, end_price, direction))
                    print(f"  [find_segments] 发现线段: 方向={direction}, 起点={seg_start_idx}, 终点={end_idx}")
                    
                    # 更新线段起点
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
    
    print(f"  [find_segments] 线段识别完成，共发现 {len(segments)} 条线段")
    return segments


def get_bi_zhongshu_list(bi_points: List, 
                         span: int = ZHONGSHU_SPAN,
                         step_formed: int = ZHONGSHU_STEP_FORMED,
                         step_none: int = ZHONGSHU_STEP_NONE) -> List[Tuple]:
    """提取笔中枢列表"""
    # 【调试输出】
    print(f"  [get_bi_zhongshu_list] 接收到的参数: span={span}, step_formed={step_formed}, step_none={step_none}")
    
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
        
        if valid and xs > last_end:
            zs_list.append((xs, xe, zl, zh))
            last_end = xe
            i += step_formed
        else:
            i += step_none
    
    return zs_list


# ============================================
# V3版评分计算函数
# ============================================

def calculate_price_position_score(current_price: float, highest: float, lowest: float) -> int:
    """计算当前价格位置评分（0-30分）"""
    mid = (highest + lowest) / 2
    
    if current_price > highest:
        return 30
    elif current_price > mid:
        return 20
    elif current_price > lowest:
        return 10
    else:
        return 0


def calculate_bi_structure_score(bi_points: List, close: np.ndarray, n: int,
                                  code: str = "", period: str = "") -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    计算笔结构评分 - V4版（修复版）
    返回: (加权总分, 结构分, 位置分)
    
    修复说明：
    原问题：超过最后一个笔端点后，结构分会根据当前价格重新计算，导致评分波动
    
    关键理解（与线段相同）：
    笔是在端点处"完成"的，但端点K线本身已经属于"新笔开始"的位置。
    当到达端点K线时，结构分可能已经跳变。
    因此，应该记录端点前一根K线（i = bi_points[-1][0] - 1）的结构分，
    这才是该笔在"结束时刻"的真正状态。
    
    修复方案：
    1. 新增last_bi_end_structure变量
    2. 当当前K线是某个笔端点的前一根时，记录该点的结构分
    3. 超出最后一个笔端点后，使用该固定值
    """
    score = np.zeros(n)
    structure_scores = np.zeros(n)  # 结构分（70分制）
    position_scores = np.zeros(n)   # 位置分（30分制）
    
    if len(bi_points) < 4:
        return score, structure_scores, position_scores
    
    # 新增：记录最后一个笔端点前一根K线的结构分，用于超出部分的评分
    last_bi_end_structure = 0
    
    # 调试输出 - 包含股票代码和周期信息
    period_str = f"[{code} {period}]" if code and period else ""
    print(f"\n{'='*60}")
    print(f"【调试-笔评分】{period_str} K线数量: {n}, 笔端点数量: {len(bi_points)}")
    print(f"\n【笔端点列表】")
    for idx, p in enumerate(bi_points):
        print(f"  笔端点{idx+1}: K线索引={p[0]}, 价格={p[1]:.2f}, 类型={p[2]}")
    
    for i in range(n):
        current_bi_idx = -1
        for j in range(len(bi_points) - 1):
            if bi_points[j][0] <= i <= bi_points[j+1][0]:
                current_bi_idx = j
                break
        
        # 关键修复：从最后一个笔端点K线本身开始，就使用固定结构分
        # 原因：端点K线属于"新笔开始"的位置，结构分可能已经跳变
        # 因此从端点K线本身（i >= last_bi_idx）开始，就使用端点前一根K线的固定结构分
        if current_bi_idx < 0 and len(bi_points) >= 4:
            last_bi_idx = bi_points[-1][0]
            if i >= last_bi_idx:  # 修改：>= 而不是 >，端点K线本身就开始使用固定值
                # 从最后一个端点K线开始：使用端点前一根K线的结构分（而非端点K线本身的计算值）
                structure_scores[i] = last_bi_end_structure
                # 位置分基于所有笔端点的高低点的关系动态计算
                all_prices = [p[1] for p in bi_points]
                highest = max(all_prices)
                lowest = min(all_prices)
                position_score = calculate_price_position_score(close[i], highest, lowest)
                position_scores[i] = position_score
                total_internal = last_bi_end_structure + position_score
                score[i] = total_internal * 0.6
                continue
        
        if current_bi_idx < 3:
            continue
        
        # 使用最后4个笔端点（如果current_bi_idx指向最后）
        if current_bi_idx >= len(bi_points) - 1:
            p0, p1, p2, p3 = bi_points[-4:]
        else:
            p0, p1, p2, p3 = bi_points[current_bi_idx-3:current_bi_idx+1]
        
        # 确定最近高(H1)、最近低(L1)、前高(H2)、前低(L2)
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
            structure_score = 70  # A1: 上升通道
        elif H1 > H2 and L1 < L2:
            structure_score = 50  # A2: 扩散上升
        elif H1 <= H2 and L1 >= L2:
            structure_score = 30  # B1: 收敛形态
        else:
            structure_score = 0   # B2: 下降通道
        
        # 位置评分（30分制）- 基于当前价格与4个端点高低点的关系
        highest = max(H1, H2)
        lowest = min(L1, L2)
        position_score = calculate_price_position_score(close[i], highest, lowest)
        
        # 保存结构分和位置分
        structure_scores[i] = structure_score
        position_scores[i] = position_score
        
        # 总分 = 结构分 + 位置分，再乘以权重0.6
        total_internal = structure_score + position_score
        score[i] = total_internal * 0.6
        
        # 关键修复：记录端点前一根K线的结构分（而非端点K线本身）
        # 原因：笔在端点处"完成"，但端点K线已属于新笔，结构分可能已跳变
        # 端点前一根K线（i == p[0] - 1）才是该笔结束时的真正状态
        if any(p[0] - 1 == i for p in bi_points[1:]):  # 从第2个端点开始（第1个端点前没有K线）
            last_bi_end_structure = structure_score
            # 找到对应的笔端点，打印详细信息
            for idx, p in enumerate(bi_points):
                if p[0] - 1 == i:
                    print(f"【调试-笔端点】笔端点{idx+1}(K线{p[0]})的前一根K线{i}，结构分={structure_score}")
                    break
    
    print(f"【调试-笔评分结束】最后一个笔端点前一根K线的结构分={last_bi_end_structure}")
    print(f"{'='*60}")
    return score, structure_scores, position_scores


def get_segment_weight_by_endpoints(endpoint_count: int) -> float:
    """
    根据线段端点数量返回权重系数（V4.1新规则）
    
    规则：
    - 4个端点以上（对应5条线段）→ 权重0.5
    - 3个端点（对应2条线段）→ 权重0.35
    - 2个端点（对应1条线段）→ 权重0.25
    - 1个端点及以下 → 权重0（无法评分）
    
    注意：端点数量 = 线段数量 × 2，但最后一个线段可能未完成
    """
    if endpoint_count >= 4:
        return 0.5
    elif endpoint_count == 3:
        return 0.35
    elif endpoint_count == 2:
        return 0.25
    else:
        return 0.0


def extract_segment_endpoints(segments: List) -> List[Tuple]:
    """
    提取线段端点，格式与笔端点相同 [(idx, price, type), ...]
    type: 'top' 表示高点，'bottom' 表示低点
    """
    endpoints = []
    for seg in segments:
        start_idx, end_idx, start_price, end_price, direction = seg
        if direction == 'up':
            # 向上线段：低点 -> 高点
            endpoints.append((start_idx, start_price, 'bottom'))
            endpoints.append((end_idx, end_price, 'top'))
        else:
            # 向下线段：高点 -> 低点
            endpoints.append((start_idx, start_price, 'top'))
            endpoints.append((end_idx, end_price, 'bottom'))
    # 按索引排序
    endpoints.sort(key=lambda x: x[0])
    return endpoints


def calculate_segment_4point_structure(endpoints: List, current_price: float) -> int:
    """
    4条及以上线段：使用4端点结构评分（参照笔的结构评分）
    endpoints: 线段端点列表 [(idx, price, type), ...]
    返回: 结构评分 (0-70分)
    """
    if len(endpoints) < 4:
        return 0
    
    # 取最近4个端点
    p0, p1, p2, p3 = endpoints[-4:]
    
    # 确定高低点
    if p3[2] == 'top':
        SH1, SL1 = p3[1], p2[1]  # 最近高、最近低
    else:
        SH1, SL1 = p2[1], p3[1]
    
    if p1[2] == 'top':
        SH2, SL2 = p1[1], p0[1]  # 前高、前低
    else:
        SH2, SL2 = p0[1], p1[1]
    
    # 判断结构类型（与笔结构评分相同逻辑）
    if SH1 > SH2 and SL1 >= SL2:
        return 70  # A1: 上升通道
    elif SH1 > SH2 and SL1 < SL2:
        return 50  # A2: 扩散上升
    elif SH1 <= SH2 and SL1 >= SL2:
        return 30  # B1: 收敛形态
    else:
        return 0   # B2: 下降通道


def calculate_segment_case_a(segments: List, current_price: float) -> int:
    """
    情况A：3条线段（N型结构评分）
    3条线段形成3个端点（2高1低 或 2低1高），构成N型结构
    """
    if len(segments) < 3:
        return 0
    
    # 提取最近3条线段的端点
    endpoints = extract_segment_endpoints(segments[-3:])
    if len(endpoints) < 3:
        return 0
    
    # 取最近3个端点
    p0, p1, p2 = endpoints[-3:]
    
    # 判断N型或倒N型
    if p2[2] == 'top':  # 倒N型（低-高-低）
        high_point = p1[1]
        low_point = min(p0[1], p2[1])
    else:  # N型（高-低-高）
        high_point = max(p0[1], p2[1])
        low_point = p1[1]
    
    # 根据当前价格位置评分
    if current_price > high_point:
        return 70
    elif current_price > low_point:
        return 50
    else:
        return 0


def calculate_segment_case_b(segments: List, current_price: float) -> int:
    """
    情况B：2条线段（N型结构评分）
    2条线段形成3个端点，构成N型结构
    """
    if len(segments) < 2:
        return 0
    
    # 提取最近2条线段的端点
    endpoints = extract_segment_endpoints(segments[-2:])
    if len(endpoints) < 3:
        return 0
    
    # 取3个端点
    p0, p1, p2 = endpoints[-3:]
    
    # 判断高低点
    if p2[2] == 'top':  # 倒N型
        high_point = p1[1]
        low_point = min(p0[1], p2[1])
    else:  # N型
        high_point = max(p0[1], p2[1])
        low_point = p1[1]
    
    # 根据当前价格位置评分
    if current_price > high_point:
        return 70
    elif current_price > low_point:
        return 50
    else:
        return 0


def calculate_segment_case_c(segment: Tuple, current_price: float) -> int:
    """
    情况C：1条线段（单线段评分）
    segment: (start_idx, end_idx, start_price, end_price, direction)
    """
    start_idx, end_idx, start_price, end_price, direction = segment
    
    h_seg = max(start_price, end_price)
    l_seg = min(start_price, end_price)
    
    if direction == 'up':
        # 向上线段
        if current_price > start_price:
            return 70
        elif current_price > l_seg:
            return 50
        else:
            return 10
    else:
        # 向下线段
        if current_price < end_price:
            return 0
        elif current_price > start_price:
            return 40
        else:
            return 20


def calculate_segment_structure_score(segments: List, close: np.ndarray, n: int, 
                                       code: str = "", period: str = "") -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    V4.1版线段结构评分 - 统一使用4端点结构评分
    返回: (加权总分, 结构分, 位置分)
    
    V4.1核心改进：
    1. 不再按线段数量区分评分方式，统一使用4端点结构评分（类似笔结构）
    2. 按端点数量而非线段数量确定权重
    3. 只要有4个端点，就使用最后4个端点判断形态（SH1, SL1, SH2, SL2）
    
    关键理解：
    - 4个端点确定后，从第3个端点（SH1）开始往后的所有K线，结构分就已经确定
    - 最后一个端点及之后的K线，使用"最后4个端点"计算出的固定结构分
    """
    score = np.zeros(n)
    structure_scores = np.zeros(n)  # 结构分（70分制）
    position_scores = np.zeros(n)   # 位置分（30分制）
    
    # 提取所有线段端点
    all_endpoints = extract_segment_endpoints(segments)
    endpoint_count = len(all_endpoints)
    
    # 根据端点数量确定权重（V4.1新规则）
    weight = get_segment_weight_by_endpoints(endpoint_count)
    
    # 调试输出 - 包含股票代码和周期信息
    period_str = f"[{code} {period}]" if code and period else ""
    print(f"\n{'='*60}")
    print(f"【调试-线段评分V4.1】{period_str} K线数量: {n}, 端点数量: {endpoint_count}, 权重: {weight}")
    
    # 输出线段信息
    print(f"\n【线段列表】")
    for idx, seg in enumerate(segments):
        print(f"  线段{idx+1}: 起点K线={seg[0]}, 终点K线={seg[1]}, 方向={seg[4]}")
    
    # 输出线段端点信息
    print(f"\n【线段端点列表】")
    for idx, ep in enumerate(all_endpoints):
        print(f"  端点{idx+1}: K线索引={ep[0]}, 价格={ep[1]:.2f}, 类型={ep[2]}")
    
    if endpoint_count < 2:
        # 端点数量不足，无法评分
        print(f"【调试-线段评分】端点数量不足({endpoint_count}<2)，返回0分")
        return score, structure_scores, position_scores
    
    # 预计算最后4个端点的结构分（用于最后一个端点及之后的K线）
    last4_structure_score = 0
    if endpoint_count >= 4:
        # 使用最后4个端点计算结构分
        last4_structure_score = calculate_segment_4point_structure(all_endpoints, close[-1])
        print(f"【调试-线段评分】最后4个端点结构分: {last4_structure_score}")
    
    for i in range(n):
        # 确定当前K线位置对应的端点索引
        # 找到当前K线所在的端点区间
        current_endpoint_idx = -1
        for j in range(len(all_endpoints) - 1):
            if all_endpoints[j][0] <= i <= all_endpoints[j+1][0]:
                current_endpoint_idx = j
                break
        
        # 关键修复：从最后一个端点K线本身开始，就使用固定结构分
        if endpoint_count > 0:
            last_endpoint_idx = all_endpoints[-1][0]
            if i >= last_endpoint_idx:
                # 从最后一个端点K线开始：使用最后4个端点的固定结构分
                if endpoint_count >= 4:
                    structure_score = last4_structure_score
                else:
                    # 端点不足4个，使用最后2个端点简单判断
                    structure_score = 35  # 默认值
                
                if i >= n-5:  # 只打印最后几条K线的调试信息
                    print(f"【调试】K线{i}是最后一个端点或之后({last_endpoint_idx})，使用固定结构分={structure_score}")
                
                structure_scores[i] = structure_score
                # 位置分基于所有端点的高低点动态计算
                if len(all_endpoints) >= 2:
                    prices = [ep[1] for ep in all_endpoints]
                    highest = max(prices)
                    lowest = min(prices)
                else:
                    highest = lowest = close[i]
                position_score = calculate_price_position_score(close[i], highest, lowest)
                position_scores[i] = position_score
                total_internal = structure_score + position_score
                score[i] = total_internal * weight
                continue
        
        # 正常情况：根据可用端点计算结构分
        if endpoint_count >= 4:
            # 有4个及以上端点：使用4端点结构评分
            # 使用到当前位置为止的端点动态计算
            available_endpoints = [ep for ep in all_endpoints if ep[0] <= i]
            if len(available_endpoints) >= 4:
                structure_score = calculate_segment_4point_structure(available_endpoints, close[i])
            elif len(all_endpoints) >= 4:
                structure_score = calculate_segment_4point_structure(all_endpoints, close[i])
            else:
                structure_score = 35  # 默认值
        elif endpoint_count >= 2:
            # 只有2-3个端点：使用简单判断
            structure_score = 35  # 默认值
        else:
            structure_score = 0
        
        # 计算位置评分（30分制）
        if len(all_endpoints) >= 2:
            prices = [ep[1] for ep in all_endpoints]
            highest = max(prices)
            lowest = min(prices)
        else:
            highest = lowest = close[i]
        position_score = calculate_price_position_score(close[i], highest, lowest)
        
        # 保存结构分和位置分
        structure_scores[i] = structure_score
        position_scores[i] = position_score
        
        # 内部总分 = 结构分 + 位置分
        total_internal = structure_score + position_score
        score[i] = total_internal * weight
    
    print(f"【调试-线段评分结束】最后一个端点及之后使用固定结构分={last4_structure_score}")
    print(f"{'='*60}")
    return score, structure_scores, position_scores


def calculate_all_scores_v4(df: pd.DataFrame, bi_points: List, segments: List, 
                            code: str = "", period: str = "") -> Dict[str, np.ndarray]:
    """V4版评分计算 - 使用新的线段结构评分算法"""
    n = len(df)
    close = df['close'].values
    
    # 笔评分: (加权总分, 结构分70, 位置分30)
    # 传入股票代码和周期，用于调试输出
    score_bi_weighted, bi_structure, bi_position = calculate_bi_structure_score(bi_points, close, n, code, period)
    score_bi_raw = score_bi_weighted / 0.6
    
    # 线段评分: (加权总分, 结构分70, 位置分30)
    # 传入股票代码和周期，用于调试输出
    score_seg_weighted, seg_structure, seg_position = calculate_segment_structure_score(segments, close, n, code, period)
    # V4.1: 使用端点数量计算原始分数
    all_endpoints = extract_segment_endpoints(segments)
    endpoint_count = len(all_endpoints)
    weight = get_segment_weight_by_endpoints(endpoint_count)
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
        'seg_raw': score_seg_raw,
        'bi_structure': bi_structure,      # 笔结构分(0-70)
        'bi_position': bi_position,        # 笔位置分(0-30)
        'seg_structure': seg_structure,    # 线段结构分(0-70)
        'seg_position': seg_position       # 线段位置分(0-30)
    }


# ============================================
# 数据库操作函数
# ============================================

def load_stock_data_from_db(code: str, bars: int = 200, period: str = 'daily') -> pd.DataFrame:
    """从数据库加载股票数据，分钟线从5分钟数据聚合"""
    db_path = get_db_path()
    
    try:
        conn = duckdb.connect(db_path)
        
        code_lower = code.lower()
        if code_lower.startswith('sh') or code_lower.startswith('sz') or code_lower.startswith('bj'):
            db_code = code_lower
        else:
            if code_lower.startswith('6') or code_lower.startswith('5'):
                db_code = 'sh' + code_lower
            else:
                db_code = 'sz' + code_lower
        
        # 日线直接查询
        if period == 'daily':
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
        
        # 分钟线从5分钟数据聚合
        # 根据周期确定聚合倍数
        agg_map = {'5min': 1, '15min': 3, '30min': 6, '60min': 12}
        agg_count = agg_map.get(period, 1)
        
        # 计算需要读取的5分钟数据条数
        need_bars = bars * agg_count
        
        query = """
            SELECT trade_date, minute_time, open, high, low, close, volume, amount
            FROM kline_5min
            WHERE code = ?
            ORDER BY minute_time DESC
            LIMIT ?
        """
        df = conn.execute(query, [db_code, need_bars]).fetchdf()
        conn.close()
        
        if df.empty:
            return pd.DataFrame()
        
        # 按时间排序
        df = df.sort_values("minute_time").reset_index(drop=True)
        
        # 聚合数据
        if agg_count > 1:
            df = aggregate_kline(df, agg_count)
        
        # 只取最后bars条
        df = df.tail(bars).reset_index(drop=True)
        
        # 处理列名：删除原始的trade_date列，将minute_time重命名为trade_date
        if 'trade_date' in df.columns and 'minute_time' in df.columns:
            df = df.drop(columns=['trade_date'])
            df = df.rename(columns={'minute_time': 'trade_date'})
        elif 'minute_time' in df.columns:
            df = df.rename(columns={'minute_time': 'trade_date'})
        
        return df
        
    except Exception as e:
        print(f"加载数据失败: {e}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()


def aggregate_kline(df: pd.DataFrame, agg_count: int) -> pd.DataFrame:
    """
    聚合K线数据（从5分钟聚合为更大周期）
    
    参数:
        df: 5分钟数据DataFrame（必须包含minute_time列）
        agg_count: 聚合倍数（3=15分钟, 6=30分钟, 12=60分钟）
    """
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


# ============================================
# GUI 类
# ============================================

class ChanlunScoreApp:
    """缠论中枢结构评分系统 GUI - v4.2 实时更新版"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("缠论中枢结构评分系统 v4.2 (实时更新版)")
        self.root.geometry("1400x800")
        
        # 当前数据
        self.current_df = None
        self.current_code = None
        self.current_period_name = None
        self.bi_points = []
        self.segments = []
        self.zs_list = []
        self.scores = None
        
        # 图表窗口相关
        self.ax = None
        self.is_chart_open = False
        
        # 参数变量
        self.period_var = tk.StringVar(value='daily')
        self.fenxing_window_var = tk.IntVar(value=FENXING_WINDOW)
        self.min_bi_count_var = tk.IntVar(value=MIN_BI_COUNT)
        self.seg_feature_window_var = tk.IntVar(value=3)
        self.seg_min_count_var = tk.IntVar(value=MIN_BI_COUNT)
        self.zs_span_var = tk.IntVar(value=ZHONGSHU_SPAN)
        self.zs_step_formed_var = tk.IntVar(value=ZHONGSHU_STEP_FORMED)
        self.zs_step_none_var = tk.IntVar(value=ZHONGSHU_STEP_NONE)
        
        # 绑定参数变化事件
        self._bind_param_changes()
        
        self._create_widgets()
    
    def _bind_param_changes(self):
        """绑定参数变化事件"""
        # 当参数改变时，提示用户可以重新分析
        self.fenxing_window_var.trace('w', self._on_param_changed)
        self.min_bi_count_var.trace('w', self._on_param_changed)
        self.seg_feature_window_var.trace('w', self._on_param_changed)
        self.seg_min_count_var.trace('w', self._on_param_changed)
        self.zs_span_var.trace('w', self._on_param_changed)
        self.zs_step_formed_var.trace('w', self._on_param_changed)
        self.zs_step_none_var.trace('w', self._on_param_changed)
    
    def _on_param_changed(self, *args):
        """参数变化回调 - 提示用户可以重新分析"""
        self.status_label.config(text="参数已修改，点击'开始分析'更新图表", foreground='#ffaa00')
    
    def _create_widgets(self):
        """创建GUI组件"""
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # ========== 第一行：股票代码、K线根数、周期选择、按钮 ==========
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
        
        # 开始分析按钮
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
        
        # ========== 第二行：参数控制区域 ==========
        params_frame = ttk.LabelFrame(main_frame, text="核心参数控制", padding="10")
        params_frame.pack(fill=tk.X, pady=10)
        
        params_container = ttk.Frame(params_frame)
        params_container.pack(fill=tk.X)
        
        # 笔识别参数
        bi_frame = ttk.LabelFrame(params_container, text="笔识别参数", padding="8")
        bi_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        bi_row1 = ttk.Frame(bi_frame)
        bi_row1.pack(fill=tk.X, pady=2)
        ttk.Label(bi_row1, text="分型窗口:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(bi_row1, from_=1, to=100, textvariable=self.fenxing_window_var, width=5).pack(side=tk.LEFT, padx=3)
        
        bi_row2 = ttk.Frame(bi_frame)
        bi_row2.pack(fill=tk.X, pady=2)
        ttk.Label(bi_row2, text="最小笔数:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(bi_row2, from_=1, to=100, textvariable=self.min_bi_count_var, width=5).pack(side=tk.LEFT, padx=3)
        
        # 线段识别参数
        seg_frame = ttk.LabelFrame(params_container, text="线段识别参数", padding="8")
        seg_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        
        seg_row1 = ttk.Frame(seg_frame)
        seg_row1.pack(fill=tk.X, pady=2)
        ttk.Label(seg_row1, text="特征窗口:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(seg_row1, from_=1, to=100, textvariable=self.seg_feature_window_var, width=5).pack(side=tk.LEFT, padx=3)
        
        seg_row2 = ttk.Frame(seg_frame)
        seg_row2.pack(fill=tk.X, pady=2)
        ttk.Label(seg_row2, text="最小笔数:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(seg_row2, from_=1, to=100, textvariable=self.seg_min_count_var, width=5).pack(side=tk.LEFT, padx=3)
        
        # 中枢识别参数
        zs_frame = ttk.LabelFrame(params_container, text="中枢识别参数", padding="8")
        zs_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        zs_row1 = ttk.Frame(zs_frame)
        zs_row1.pack(fill=tk.X, pady=2)
        ttk.Label(zs_row1, text="中枢跨度:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(zs_row1, from_=1, to=100, textvariable=self.zs_span_var, width=5).pack(side=tk.LEFT, padx=3)
        
        zs_row2 = ttk.Frame(zs_frame)
        zs_row2.pack(fill=tk.X, pady=2)
        ttk.Label(zs_row2, text="形成步进:", width=12).pack(side=tk.LEFT)
        ttk.Spinbox(zs_row2, from_=1, to=100, textvariable=self.zs_step_formed_var, width=5).pack(side=tk.LEFT, padx=3)
        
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
            messagebox.showerror("错误", "finplot 未安装！\n请运行: pip install finplot PyQt5")
            return
        
        code = self.code_entry.get().strip()
        
        try:
            bars = int(self.bars_entry.get().strip())
        except ValueError:
            bars = 200
        
        if not code:
            messagebox.showerror("错误", "请输入股票代码！")
            return
        
        # 获取当前周期
        period = self.period_var.get()
        period_name_map = {
            'daily': '日线',
            '60min': '60分钟',
            '30min': '30分钟',
            '15min': '15分钟',
            '5min': '5分钟'
        }
        period_name = period_name_map.get(period, '日线')
        
        # 禁用按钮
        self.analyze_btn.config(state=tk.DISABLED)
        self.status_label.config(text=f"正在加载{period_name}数据...")
        self.root.update()
        
        # 在新线程中执行分析
        thread = threading.Thread(target=self._do_analysis, args=(code, bars, period, period_name))
        thread.daemon = True
        thread.start()
    
    def _do_analysis(self, code: str, bars: int, period: str, period_name: str):
        """执行分析"""
        try:
            self.root.after(0, lambda: self.status_label.config(text=f"正在从数据库加载{period_name}数据..."))
            df = load_stock_data_from_db(code, bars, period)
            
            if df.empty:
                self.root.after(0, lambda: self._on_analysis_error(f"未找到{period_name}数据！"))
                return
            
            self.current_df = df
            self.current_code = code
            self.current_period_name = period_name
            
            # 使用当前参数计算
            self._recalculate_with_params()
            
        except Exception as e:
            import traceback
            print(f"[ERROR] 分析失败: {e}")
            traceback.print_exc()
            self.root.after(0, lambda: self._on_analysis_error(str(e)))
    
    def _recalculate_with_params(self):
        """使用当前参数重新计算"""
        if self.current_df is None:
            return
        
        df = self.current_df
        
        # 获取当前参数值
        fenxing_window = self.fenxing_window_var.get()
        min_bi_count = self.min_bi_count_var.get()
        seg_feature_window = self.seg_feature_window_var.get()
        seg_min_count = self.seg_min_count_var.get()
        zs_span = self.zs_span_var.get()
        zs_step_formed = self.zs_step_formed_var.get()
        zs_step_none = self.zs_step_none_var.get()
        
        self.root.after(0, lambda: self.status_label.config(text="正在计算缠论结构..."))
        
        # 使用当前参数计算
        print(f"\n{'='*60}")
        print(f"【线段识别参数调试】")
        print(f"  分型窗口: {fenxing_window}")
        print(f"  最小笔数: {min_bi_count}")
        print(f"  线段特征窗口: {seg_feature_window}")
        print(f"  线段最小笔数: {seg_min_count}")
        print(f"{'='*60}")
        
        bi_points = find_bi_points(df, window=fenxing_window)
        segments = find_segments_by_feature_sequence(bi_points, 
                                                      min_bi_count=seg_min_count,
                                                      feature_window=seg_feature_window)
        zs_list = get_bi_zhongshu_list(bi_points, span=zs_span, 
                                       step_formed=zs_step_formed, 
                                       step_none=zs_step_none)
        
        print(f"\n【线段识别结果】")
        print(f"  笔端点数量: {len(bi_points)}")
        print(f"  线段数量: {len(segments)}")
        if segments:
            for idx, seg in enumerate(segments):
                print(f"  线段{idx+1}: 起点={seg[0]}, 终点={seg[1]}, 方向={seg[4]}")
        print(f"{'='*60}\n")
        
        self.bi_points = bi_points
        self.segments = segments
        self.zs_list = zs_list
        
        self.root.after(0, lambda: self.status_label.config(text="正在计算评分..."))
        # 传入股票代码和周期，用于调试输出
        scores = calculate_all_scores_v4(df, bi_points, segments, self.current_code, self.current_period_name)
        self.scores = scores
        
        self.root.after(0, lambda: self._on_analysis_complete())
    
    def _on_analysis_complete(self):
        """分析完成回调"""
        self.analyze_btn.config(state=tk.NORMAL)
        self.status_label.config(text="分析完成！可以修改参数后重新点击'开始分析'", foreground='#4ecdc4')
        
        # 更新结果显示
        self._update_result_text()
        
        # 打开图表
        self._open_finplot_chart()
    
    def _update_result_text(self):
        """更新结果文本"""
        code = self.current_code
        data_count = len(self.current_df)
        bi_count = len(self.bi_points)
        seg_count = len(self.segments)
        zs_count = len(self.zs_list)
        scores = self.scores
        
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

当前参数:
  • 分型窗口: {self.fenxing_window_var.get()}
  • 最小笔数: {self.min_bi_count_var.get()}
  • 中枢跨度: {self.zs_span_var.get()}
  • 形成步进: {self.zs_step_formed_var.get()}
  • 未形成步进: {self.zs_step_none_var.get()}

提示: 修改上方参数后，点击"开始分析"按钮重新计算"""
        
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(tk.END, result)
    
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
        df_plot['datetime'] = pd.to_datetime(df_plot['trade_date'])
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
        # 添加结构分和位置分
        df_plot['bi_structure'] = scores['bi_structure']
        df_plot['bi_position'] = scores['bi_position']
        df_plot['seg_structure'] = scores['seg_structure']
        df_plot['seg_position'] = scores['seg_position']
        
        # 创建4图布局：主图 + 3个副图
        self.ax = fplt.create_plot(f"缠论评分 - {self.current_code} {self.current_period_name} K线图", 
                                   init_zoom_periods=100, 
                                   maximize=False, 
                                   rows=4)
        
        # 主图：K线
        fplt.candlestick_ochl(df_plot[['Open', 'Close', 'High', 'Low']], ax=self.ax[0])
        
        # 绘制笔（白色线）
        for i in range(len(bi_points) - 1):
            x1, y1, t1 = bi_points[i]
            x2, y2, t2 = bi_points[i+1]
            time1 = df_plot.index[x1]
            time2 = df_plot.index[x2]
            fplt.add_line((time1, y1), (time2, y2), color='#ffffff', width=2, ax=self.ax[0])
        
        # 绘制线段（黄色线）
        for seg in segments:
            x1, x2, y1, y2, direction = seg
            time1 = df_plot.index[x1]
            time2 = df_plot.index[x2]
            fplt.add_line((time1, y1), (time2, y2), color='#ffff00', width=3, ax=self.ax[0])
        
        # 绘制笔中枢（橙色框）
        for zs in zs_list:
            xs, xe, zl, zh = zs
            time_start = df_plot.index[xs]
            time_end = df_plot.index[xe]
            fplt.add_line((time_start, zl), (time_end, zl), color='#ffaa00', width=1, ax=self.ax[0])
            fplt.add_line((time_start, zh), (time_end, zh), color='#ffaa00', width=1, ax=self.ax[0])
        
        # 在主图右上角显示参数信息
        param_text = f"笔:{self.fenxing_window_var.get()}-{self.min_bi_count_var.get()}  " \
                     f"线段:{self.seg_feature_window_var.get()}-{self.seg_min_count_var.get()}  " \
                     f"中枢:{self.zs_span_var.get()}-{self.zs_step_formed_var.get()}-{self.zs_step_none_var.get()}"
        
        try:
            # 在右上角偏左下方位置添加参数说明
            # 位置：从右边数第30个K线，高度为最高价的90%
            text_idx = max(len(df_plot) - 30, 10)
            text_y = df_plot['High'].max() * 0.98
            fplt.add_text((df_plot.index[text_idx], text_y),
                          param_text, color='#ffffff', ax=self.ax[0])
        except Exception as e:
            print(f"【调试】添加参数标注失败: {e}")
        
        # 副图1：笔和线段的原始评分（0-100分制）
        fplt.plot(df_plot['bi_score'], color='#ffffff', width=2, ax=self.ax[1])
        fplt.plot(df_plot['seg_score'], color='#ffff00', width=2, ax=self.ax[1])
        fplt.plot(df_plot['total_score'], color='#ff2222', width=3, ax=self.ax[1])
        # 添加参考线
        fplt.add_line((df_plot.index[0], 80), (df_plot.index[-1], 80),
                      color='#ff6666', width=1, style='--', ax=self.ax[1])
        fplt.add_line((df_plot.index[0], 50), (df_plot.index[-1], 50),
                      color='white', width=1, style='--', ax=self.ax[1])
        fplt.add_line((df_plot.index[0], 30), (df_plot.index[-1], 30),
                      color='#66ff66', width=1, style='--', ax=self.ax[1])
        try:
            fplt.add_text((df_plot.index[10], 95), "白=笔分 黄=线段分 红=总分", color='white', ax=self.ax[1])
        except:
            pass
        
        # 副图2：笔的结构分和位置分
        fplt.plot(df_plot['bi_structure'], color='#ffffff', width=2, ax=self.ax[2])  # 白色：结构分
        fplt.plot(df_plot['bi_position'], color='#ffff00', width=2, ax=self.ax[2])   # 黄色：位置分
        fplt.add_line((df_plot.index[0], 70), (df_plot.index[-1], 70),
                      color='#ff6666', width=1, style='--', ax=self.ax[2])
        fplt.add_line((df_plot.index[0], 35), (df_plot.index[-1], 35),
                      color='white', width=1, style='--', ax=self.ax[2])
        try:
            fplt.add_text((df_plot.index[10], 65), "白=笔结构分(70) 黄=笔位置分(30)", color='white', ax=self.ax[2])
        except:
            pass
        
        # 副图3：线段的结构分和位置分
        fplt.plot(df_plot['seg_structure'], color='#ff8888', width=2, ax=self.ax[3])  # 浅红色：结构分
        fplt.plot(df_plot['seg_position'], color='#88ff88', width=2, ax=self.ax[3])   # 浅绿色：位置分
        fplt.add_line((df_plot.index[0], 70), (df_plot.index[-1], 70),
                      color='#ff6666', width=1, style='--', ax=self.ax[3])
        fplt.add_line((df_plot.index[0], 35), (df_plot.index[-1], 35),
                      color='white', width=1, style='--', ax=self.ax[3])
        try:
            fplt.add_text((df_plot.index[10], 65), "浅红=线段结构分(70) 浅绿=线段位置分(30)", color='white', ax=self.ax[3])
        except:
            pass
        
        # 设置X轴刻度标签 - 每隔20个K线显示索引号
        try:
            # 为所有子图设置X轴刻度
            for ax_idx, ax in enumerate(self.ax):
                # 获取底部轴 (PyQtGraph API)
                bottom_axis = ax.getAxis('bottom')
                
                # 创建刻度位置和标签 - 使用索引位置
                ticks = []
                for i in range(0, len(df_plot), 20):  # 每隔20个
                    if i < len(df_plot):
                        # finplot 内部使用索引作为X坐标
                        x_pos = i
                        ticks.append((x_pos, str(i)))  # (位置, 标签)
                
                # 设置X轴刻度 - 使用 PyQtGraph 的 setTicks 方法
                if ticks:
                    # setTicks 接受一个列表的列表
                    bottom_axis.setTicks([ticks])
                    
        except Exception as e:
            print(f"【调试】设置X轴刻度失败: {e}")
        
        # 十字光标信息 - 暂时禁用，避免finplot内部错误
        # 错误原因：finplot的crosshair回调在某些情况下会抛出TypeError
        # def crosshair_info(x, y, ax, *args):
        #     try:
        #         if x not in df_plot.index:
        #             return ""
        #         row = df_plot.loc[x]
        #         return (f"{x.strftime('%Y-%m-%d')} "
        #                 f"O:{row['Open']:.2f} H:{row['High']:.2f} L:{row['Low']:.2f} C:{row['Close']:.2f}")
        #     except Exception:
        #         return ""
        # fplt.add_crosshair_info(crosshair_info, ax=self.ax[0])
        
        # 非阻塞显示图表
        fplt.show(qt_exec=False)
        self.is_chart_open = True
    
    def _on_analysis_error(self, error_msg: str):
        """分析错误回调"""
        self.analyze_btn.config(state=tk.NORMAL)
        self.status_label.config(text="分析失败", foreground='#ff6b6b')
        
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(tk.END, f"错误: {error_msg}")
        
        messagebox.showerror("错误", f"分析失败: {error_msg}")


# ============================================
# 主程序入口
# ============================================

def main():
    """主程序入口"""
    if not FINPLOT_AVAILABLE:
        print("\n错误: finplot 或 PyQt5 未安装！")
        print("请运行以下命令安装: pip install finplot PyQt5")
        sys.exit(1)
    
    root = tk.Tk()
    app = ChanlunScoreApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
