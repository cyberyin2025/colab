#基于DEEPSEEK的方案
"""
chanlun5_1_scoring.py - 缠论分析 + 结构评分副图
- 主图：K线 + 笔（蓝）+ 线段（黄）+ 笔中枢（橙）+ 线段中枢（紫）
- 副图：笔评分、线段评分、中枢评分、总分曲线
- 评分基于最近结构动态计算，反映当前走势健康度
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import matplotlib.gridspec as gridspec
import os

# 设置matplotlib支持中文显示
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题

# ============================================
# 可调参数（与之前相同，新增评分窗口参数）
# ============================================
FENXING_WINDOW = 2
MIN_BI_COUNT = 4

# 中枢识别参数（笔中枢）
ZHONGSHU_SPAN = 5
ZHONGSHU_STEP_FORMED = 6
ZHONGSHU_STEP_NONE = 2

# 线段中枢参数
SEGMENT_ZHONGSHU_SPAN = 20
SEGMENT_ZHONGSHU_STEP_FORMED = 6
SEGMENT_ZHONGSHU_STEP_NONE = 2

# 绘制开关
DRAW_BI = True
DRAW_SEGMENT = True
DRAW_BI_ZHONGSHU = True
DRAW_SEGMENT_ZHONGSHU = False

# 中枢质量过滤参数
ZHONGSHU_TREND_THRESHOLD = 1.0
ZHONGSHU_MIN_OVERLAP_RATIO = 0.25
ENABLE_TREND_FILTER = True

# ========== 新增评分参数 ==========
BI_SCORE_WINDOW = 5          # 笔评分窗口大小
BI_SCORE_WEIGHTS = [0.4, 0.3, 0.2, 0.1]  # 形态、幅度、时间、协调性
SEGMENT_SCORE_WEIGHTS = [0.4, 0.3, 0.2, 0.1]  # 突破、流畅、斜率、成交量
ZHONGSHU_SCORE_WEIGHTS = [0.3, 0.2, 0.2, 0.2, 0.1]  # 形态、宽度、时间、位置、突破
FINAL_WEIGHTS = [0.2, 0.3, 0.5]  # 笔、线段、中枢的最终权重

# ============================================
# 基础函数（从chanlun2_1.py复制）
# ============================================

def load_stock_data_from_csv(csv_filename="600011_daily.csv"):
    """从CSV文件加载股票数据"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(script_dir, csv_filename)
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"数据文件不存在: {csv_path}")
    df = pd.read_csv(csv_path)
    df['date'] = pd.to_datetime(df['date'])
    print(f"加载 {len(df)} 条K线数据")
    return df

def plot_candlestick(ax, df, width=0.6):
    """绘制K线蜡烛图"""
    for i in range(len(df)):
        open_price = df['open'].iloc[i]
        high_price = df['high'].iloc[i]
        low_price = df['low'].iloc[i]
        close_price = df['close'].iloc[i]
        if close_price >= open_price:
            color = '#ff4444'
            edge_color = '#ff4444'
        else:
            color = '#00cc66'
            edge_color = '#00cc66'
        height = abs(close_price - open_price)
        if height < 0.001:
            height = 0.01
        rect = patches.Rectangle(
            (i - width/2, min(open_price, close_price)),
            width, height,
            facecolor=color, edgecolor=edge_color, linewidth=1, zorder=2
        )
        ax.add_patch(rect)
        ax.plot([i, i], [low_price, high_price], color=edge_color, linewidth=0.8, zorder=1)

def find_bi_points(df, window=FENXING_WINDOW):
    """找笔的端点（顶底分型交替）"""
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

def find_temporary_bi(bi_points, df):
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
        for i in range(last_idx + temp_window, n - temp_window):
            if high[i] == max(high[i-temp_window:i+temp_window+1]):
                return (last_idx, i, last_price, high[i], 'up')
    else:
        for i in range(last_idx + temp_window, n - temp_window):
            if low[i] == min(low[i-temp_window:i+temp_window+1]):
                return (last_idx, i, last_price, low[i], 'down')
    return None

def find_segments_by_feature_sequence(bi_points, min_bi_count=MIN_BI_COUNT):
    """基于特征序列分型的线段识别"""
    if len(bi_points) < min_bi_count:
        return []
    segments = []
    n = len(bi_points)
    seg_start_idx = 0
    seg_start_price = bi_points[0][1]
    seg_start_type = bi_points[0][2]
    i = 1
    bi_count = 1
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
                        segments.append((bi_points[seg_start_idx][0], end_idx, seg_start_price, end_price, 'up'))
                        for j in range(seg_start_idx, n):
                            if bi_points[j][0] == end_idx:
                                seg_start_idx = j
                                break
                        seg_start_price = bi_points[seg_start_idx][1]
                        seg_start_type = bi_points[seg_start_idx][2]
                        bi_count = 0
                        feature_seq = []
                        i = seg_start_idx
                        continue
                else:
                    if f2[1] <= f1[1] or f2[1] <= f3[1]:
                        end_idx = f2[0]
                        end_price = f2[1]
                        segments.append((bi_points[seg_start_idx][0], end_idx, seg_start_price, end_price, 'down'))
                        for j in range(seg_start_idx, n):
                            if bi_points[j][0] == end_idx:
                                seg_start_idx = j
                                break
                        seg_start_price = bi_points[seg_start_idx][1]
                        seg_start_type = bi_points[seg_start_idx][2]
                        bi_count = 0
                        feature_seq = []
                        i = seg_start_idx
                        continue
        bi_count += 1
        i += 1
    return segments

def is_valid_zhongshu_by_quality(low1, high1, low2, high2, low3, high3,
                                  trend_threshold=ZHONGSHU_TREND_THRESHOLD,
                                  min_overlap_ratio=ZHONGSHU_MIN_OVERLAP_RATIO):
    """判断三笔是否构成有效的震荡中枢"""
    zs_low = max(low1, low2, low3)
    zs_high = min(high1, high2, high3)
    if zs_high <= zs_low:
        return False
    mid1 = (low1 + high1)/2
    mid2 = (low2 + high2)/2
    mid3 = (low3 + high3)/2
    trend_strength = abs(mid3 - mid1) / (zs_high - zs_low + 1e-9)
    if trend_strength > trend_threshold:
        return False
    overlap_height = zs_high - zs_low
    total_height = max(high1, high2, high3) - min(low1, low2, low3)
    overlap_ratio = overlap_height / (total_height + 1e-9)
    if overlap_ratio < min_overlap_ratio:
        return False
    return True

def get_bi_zhongshu_list(bi_points, span=ZHONGSHU_SPAN, use_trend_filter=ENABLE_TREND_FILTER):
    """提取笔中枢列表（供评分使用）"""
    zs_list = []
    if len(bi_points) < 6:
        return zs_list
    i = 0
    last_end = -1
    while i <= len(bi_points)-6:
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
        if use_trend_filter:
            valid = valid and is_valid_zhongshu_by_quality(l1, h1, l2, h2, l3, h3)
        if valid and xs > last_end:
            zs_list.append((xs, xe, zl, zh))
            last_end = xe
            i += ZHONGSHU_STEP_FORMED
        else:
            i += ZHONGSHU_STEP_NONE
    return zs_list

def draw_bi_zhongshu(ax, bi_points):
    """绘制笔中枢"""
    zs_list = get_bi_zhongshu_list(bi_points)
    for idx, (s, e, zl, zh) in enumerate(zs_list):
        rect = patches.Rectangle((s, zl), e-s, zh-zl,
                                 edgecolor='#ffaa00', facecolor='#ffaa00', alpha=0.3, lw=2, zorder=0)
        ax.add_patch(rect)
        ax.text((s+e)/2, zh, f'中枢{idx+1}', color='white', fontsize=9, ha='center', zorder=5)

def draw_segment_zhongshu(ax, segments):
    """绘制线段中枢"""
    return

# ============================================
# 新增评分函数
# ============================================

def compute_bi_score_for_window(bi_points, end_index):
    """
    计算截至 end_index 的笔评分（取最近 BI_SCORE_WINDOW 笔）
    """
    if len(bi_points) < 2:
        return 50.0  # 默认分
    
    # 找到最后一个端点在 end_index 之前的笔
    last_bi_idx = None
    for i in range(len(bi_points)-1):
        if bi_points[i+1][0] <= end_index:
            last_bi_idx = i
        else:
            break
    if last_bi_idx is None:
        return 50.0
    
    # 收集最近 N 笔
    bi_list = []
    start = max(0, last_bi_idx - BI_SCORE_WINDOW + 1)
    for i in range(start, last_bi_idx+1):
        bi_list.append((bi_points[i], bi_points[i+1]))
    
    if len(bi_list) == 0:
        return 50.0
    
    scores = []
    # 对每笔单独评分
    for j, (p1, p2) in enumerate(bi_list):
        # 笔的端点
        x1, y1, t1 = p1
        x2, y2, t2 = p2
        # 笔的高低点
        low = min(y1, y2)
        high = max(y1, y2)
        # 笔的方向
        direction = 'up' if (t1=='bottom' and t2=='top') else 'down'
        
        # 1. 形态分（基于与前一笔的比较）
        if j > 0:
            prev_p1, prev_p2 = bi_list[j-1]
            prev_high = max(prev_p1[1], prev_p2[1])
            prev_low = min(prev_p1[1], prev_p2[1])
            # 当前高 vs 前高，当前低 vs 前低
            h1 = high
            h2 = prev_high
            l1 = low
            l2 = prev_low
            if h1 > h2 and l1 > l2:
                form_score = 100
            elif h1 > h2 and l1 < l2:
                form_score = 80
            elif h1 < h2 and l1 > l2:
                form_score = 60
            else:
                form_score = 20
        else:
            form_score = 60  # 无前笔，中性
        
        # 2. 幅度分（相对于最近5笔平均）
        all_amplitudes = [abs(bi_list[k][1][1] - bi_list[k][0][1]) for k in range(len(bi_list))]
        avg_amp = np.mean(all_amplitudes) if all_amplitudes else 1e-9
        amp = abs(y2 - y1)
        amp_score = min(100, 100 * amp / (avg_amp + 1e-9))
        
        # 3. 时间分（笔的K线跨度，最佳区间[5,20]）
        span = abs(x2 - x1)
        if span < 5:
            time_score = 60 * (span / 5)
        elif span <= 20:
            time_score = 100
        else:
            time_score = 100 * (20 / span)
        
        # 4. 协调性分（与前笔方向一致且幅度更大则加分）
        if j > 0:
            prev_dir = 'up' if (bi_list[j-1][0][2]=='bottom' and bi_list[j-1][1][2]=='top') else 'down'
            if direction == prev_dir:
                # 方向一致，看幅度比
                prev_amp = abs(bi_list[j-1][1][1] - bi_list[j-1][0][1])
                if amp > prev_amp:
                    coord_score = 80
                else:
                    coord_score = 60
            else:
                coord_score = 40
        else:
            coord_score = 50
        
        # 加权平均
        score = (form_score * BI_SCORE_WEIGHTS[0] +
                 amp_score * BI_SCORE_WEIGHTS[1] +
                 time_score * BI_SCORE_WEIGHTS[2] +
                 coord_score * BI_SCORE_WEIGHTS[3])
        scores.append(score)
    
    # 对窗口内笔按时间加权平均（越近权重越高）
    if len(scores) > 1:
        weights = np.arange(1, len(scores)+1)  # 1,2,...,N
        final_score = np.average(scores, weights=weights)
    else:
        final_score = scores[0]
    return final_score

def compute_segment_score(segments, bi_points, end_index):
    """
    计算截至 end_index 的线段评分
    """
    if len(segments) == 0:
        return 50.0
    
    # 找到最后一个完成的线段
    last_seg = None
    for seg in segments:
        if seg[1] <= end_index:
            last_seg = seg
        else:
            break
    if last_seg is None:
        return 50.0
    
    # 1. 方向与突破分
    if len(segments) >= 2:
        prev_seg = None
        for seg in segments:
            if seg[1] <= last_seg[0]:
                prev_seg = seg
        if prev_seg:
            # 上升线段看是否创新高，下跌线段看是否创新低
            if last_seg[4] == 'up':
                if last_seg[3] > prev_seg[3]:
                    break_score = 100
                elif last_seg[2] > prev_seg[2]:
                    break_score = 70
                else:
                    break_score = 30
            else:
                if last_seg[3] < prev_seg[3]:
                    break_score = 100
                elif last_seg[2] < prev_seg[2]:
                    break_score = 70
                else:
                    break_score = 30
        else:
            break_score = 50
    else:
        break_score = 50
    
    # 2. 内部笔流畅度：计算线段内笔的幅度标准差/均值
    smooth_score = 70  # 默认值
    if bi_points and len(bi_points) >= 2:
        seg_start_idx = last_seg[0]
        seg_end_idx = last_seg[1]
        # 找出落在线段范围内的笔
        bi_in_segment = []
        for i in range(len(bi_points) - 1):
            bi_start = bi_points[i][0]
            bi_end = bi_points[i + 1][0]
            # 笔完全在线段范围内
            if seg_start_idx <= bi_start and bi_end <= seg_end_idx:
                bi_amp = abs(bi_points[i + 1][1] - bi_points[i][1])
                bi_in_segment.append(bi_amp)
        
        if len(bi_in_segment) >= 2:
            # 计算变异系数 (CV = 标准差/均值)，越小表示越流畅
            mean_amp = np.mean(bi_in_segment)
            std_amp = np.std(bi_in_segment)
            if mean_amp > 0:
                cv = std_amp / mean_amp
                # CV 越小越流畅，得分越高
                if cv < 0.3:
                    smooth_score = 100
                elif cv < 0.5:
                    smooth_score = 80
                elif cv < 0.8:
                    smooth_score = 60
                else:
                    smooth_score = 40
    
    # 3. 斜率稳定性：线段斜率相对于历史平均
    slope = (last_seg[3] - last_seg[2]) / (last_seg[1] - last_seg[0] + 1e-9)
    if abs(slope) < 0.01:
        slope_score = 50
    elif abs(slope) < 0.05:
        slope_score = 80
    else:
        slope_score = 100 - min(100, abs(slope)*100)
    
    # 4. 成交量配合（无数据，给固定0.5）
    volume_score = 50
    
    score = (break_score * SEGMENT_SCORE_WEIGHTS[0] +
             smooth_score * SEGMENT_SCORE_WEIGHTS[1] +
             slope_score * SEGMENT_SCORE_WEIGHTS[2] +
             volume_score * SEGMENT_SCORE_WEIGHTS[3])
    return score

def compute_zhongshu_score(bi_zhongshu_list, end_index):
    """
    计算截至 end_index 的中枢评分
    bi_zhongshu_list: 已计算好的中枢列表 [(start, end, low, high), ...]
    """
    if len(bi_zhongshu_list) == 0:
        return 50.0
    
    # 找到最后一个完成的中枢
    last_zs = None
    for zs in bi_zhongshu_list:
        if zs[1] <= end_index:
            last_zs = zs
        else:
            break
    if last_zs is None:
        return 50.0
    
    # 1. 形态分：通过三笔高低点收敛/扩散（简化：用中枢宽度与三笔总高度比）
    # 由于中枢列表只有区间，缺少内部三笔细节，这里用宽度/总高度估算
    # 我们直接给默认
    form_score = 70
    
    # 2. 宽度分：中枢高度/当前价格，取历史中位数
    width = last_zs[3] - last_zs[2]
    price_mid = (last_zs[3] + last_zs[2]) / 2
    width_ratio = width / price_mid
    if width_ratio < 0.02:
        width_score = 90
    elif width_ratio < 0.05:
        width_score = 80
    elif width_ratio < 0.10:
        width_score = 60
    else:
        width_score = 40
    
    # 3. 时间分：中枢持续时间（K线根数）
    duration = last_zs[1] - last_zs[0]
    if 8 <= duration <= 15:
        time_score = 100
    elif duration < 8:
        time_score = 60 * (duration / 8)
    else:
        time_score = 100 * (15 / duration)
    
    # 4. 位置分：与前一个中枢比较
    if len(bi_zhongshu_list) >= 2:
        prev_zs = bi_zhongshu_list[-2]
        if last_zs[2] > prev_zs[3]:  # 当前中枢低点高于前一中枢高点，上升趋势
            position_score = 90
        elif last_zs[3] < prev_zs[2]:  # 下降趋势
            position_score = 20
        else:
            position_score = 50
    else:
        position_score = 50
    
    # 5. 突破状态：根据当前价格与中枢的关系
    # 需要当前价格，这里简化，给默认
    break_score = 50
    
    score = (form_score * ZHONGSHU_SCORE_WEIGHTS[0] +
             width_score * ZHONGSHU_SCORE_WEIGHTS[1] +
             time_score * ZHONGSHU_SCORE_WEIGHTS[2] +
             position_score * ZHONGSHU_SCORE_WEIGHTS[3] +
             break_score * ZHONGSHU_SCORE_WEIGHTS[4])
    return score

def compute_all_scores(bi_points, segments, bi_zhongshu_list, total_len):
    """
    为每个K线索引计算各项评分
    返回: bi_scores, seg_scores, zs_scores, total_scores (list)
    """
    bi_scores = []
    seg_scores = []
    zs_scores = []
    total_scores = []
    for idx in range(total_len):
        # 笔评分
        bs = compute_bi_score_for_window(bi_points, idx)
        # 线段评分（传入bi_points计算内部笔流畅度）
        ss = compute_segment_score(segments, bi_points, idx)
        # 中枢评分
        zs = compute_zhongshu_score(bi_zhongshu_list, idx)
        bi_scores.append(bs)
        seg_scores.append(ss)
        zs_scores.append(zs)
        total_scores.append(bs*FINAL_WEIGHTS[0] + ss*FINAL_WEIGHTS[1] + zs*FINAL_WEIGHTS[2])
    return bi_scores, seg_scores, zs_scores, total_scores

def draw_chart_with_scoring(ax_main, ax_sub, df, bi_points, segments, bi_zhongshu_list, title_suffix, temp_bi=None):
    """
    绘制主图（K线+笔+线段+中枢）和副图（评分曲线）
    """
    # 主图绘制（原有逻辑）
    plot_candlestick(ax_main, df)
    
    if DRAW_BI:
        for i in range(len(bi_points)-1):
            x1, y1, t1 = bi_points[i]
            x2, y2, t2 = bi_points[i+1]
            ax_main.plot([x1, x2], [y1, y2], color='#0080ff', linewidth=2, zorder=3)
            ax_main.scatter(x1, y1, c='red' if t1=='top' else 'green', s=40, zorder=4, edgecolors='white', linewidths=0.5)
            ax_main.scatter(x2, y2, c='red' if t2=='top' else 'green', s=40, zorder=4, edgecolors='white', linewidths=0.5)
        if temp_bi:
            x1, x2, y1, y2, bi_type = temp_bi
            ax_main.plot([x1, x2], [y1, y2], color='#0080ff', linewidth=2, zorder=3)
            end_type = 'top' if bi_type == 'up' else 'bottom'
            ax_main.scatter(x2, y2, c='red' if end_type=='top' else 'green', s=40, zorder=4, edgecolors='white', linewidths=0.5)
    
    if DRAW_SEGMENT:
        for seg in segments:
            x1, x2, y1, y2, direction = seg
            ax_main.plot([x1, x2], [y1, y2], color='#ffff00', linewidth=3, zorder=5)
            ax_main.scatter(x1, y1, c='orange', s=80, zorder=6, edgecolors='white', linewidths=1)
            ax_main.scatter(x2, y2, c='orange', s=80, zorder=6, edgecolors='white', linewidths=1)
    
    if DRAW_BI_ZHONGSHU:
        draw_bi_zhongshu(ax_main, bi_points)  # 原函数已定义，此处略
    
    if DRAW_SEGMENT_ZHONGSHU:
        draw_segment_zhongshu(ax_main, segments)
    
    ax_main.set_title(f'缠论分析 - 600011 - {title_suffix}', fontsize=14, color='white')
    ax_main.set_xlabel('K线序号', fontsize=12, color='white')
    ax_main.set_ylabel('价格', fontsize=12, color='white')
    ax_main.tick_params(colors='white')
    ax_main.grid(True, alpha=0.2, color='gray')
    price_range = df['high'].max() - df['low'].min()
    ax_main.set_ylim(df['low'].min() - price_range*0.05, df['high'].max() + price_range*0.05)
    
    # 计算评分曲线
    total_len = len(df)
    bi_scores, seg_scores, zs_scores, total_scores = compute_all_scores(
        bi_points, segments, bi_zhongshu_list, total_len)
    
    # 副图绘制
    x_vals = np.arange(total_len)
    ax_sub.plot(x_vals, bi_scores, color='cyan', linewidth=1.5, label='笔评分')
    ax_sub.plot(x_vals, seg_scores, color='lime', linewidth=1.5, label='线段评分')
    ax_sub.plot(x_vals, zs_scores, color='magenta', linewidth=1.5, label='中枢评分')
    ax_sub.plot(x_vals, total_scores, color='red', linewidth=2.5, label='总分')
    ax_sub.set_ylim(0, 100)
    ax_sub.set_ylabel('评分 (0-100)', fontsize=10, color='white')
    ax_sub.set_xlabel('K线序号', fontsize=10, color='white')
    ax_sub.tick_params(colors='white')
    ax_sub.grid(True, alpha=0.2, color='gray')
    ax_sub.legend(loc='upper left', fontsize=8, facecolor='black', edgecolor='white', labelcolor='white')
    ax_sub.set_title('缠论结构评分', fontsize=12, color='white')

def analyze_and_plot_with_scoring(df, stock_code="600011"):
    """
    主函数：分析并绘制主图+副图
    """
    # 1. 找笔
    bi_points = find_bi_points(df)
    print(f"找到 {len(bi_points)} 个笔端点")
    
    # 2. 找线段
    segments = find_segments_by_feature_sequence(bi_points)
    print(f"找到 {len(segments)} 条线段")
    
    # 3. 计算笔中枢列表（供评分使用）
    bi_zhongshu_list = get_bi_zhongshu_list(bi_points)
    
    # 4. 临时笔
    temp_bi = find_temporary_bi(bi_points, df)
    
    # 5. 绘图（双轴）
    fig = plt.figure(figsize=(16, 12), facecolor='black')
    gs = gridspec.GridSpec(2, 1, height_ratios=[3, 1])
    ax_main = plt.subplot(gs[0], facecolor='black')
    ax_sub = plt.subplot(gs[1], facecolor='black', sharex=ax_main)
    
    draw_chart_with_scoring(ax_main, ax_sub, df, bi_points, segments, bi_zhongshu_list, 
                            '蓝线:笔 | 黄线:线段 | 橙框:笔中枢 | 紫框:线段中枢', temp_bi)
    
    plt.tight_layout()
    output_path = os.path.join(os.path.dirname(__file__), 'chanlun_scoring_output.png')
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='black')
    print(f"\n图表已保存到: {output_path}")
    plt.show()
    return bi_points, segments

if __name__ == "__main__":
    print("缠论分析 + 结构评分副图")
    try:
        df = load_stock_data_from_csv("600011_daily.csv")
        bi, seg = analyze_and_plot_with_scoring(df)
        print(f"\n结果: 笔端点 {len(bi)} 个, 线段 {len(seg)} 条")
    except Exception as e:
        print(f"错误: {e}")