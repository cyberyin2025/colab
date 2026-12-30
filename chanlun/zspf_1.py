#基于豆包的方案

# ============================================
# 核心可调参数（不变）
# ============================================
FENXING_WINDOW = 2
MIN_BI_COUNT = 4
ZHONGSHU_SPAN = 5
ZHONGSHU_STEP_FORMED = 6
ZHONGSHU_STEP_NONE = 2
SEGMENT_ZHONGSHU_SPAN = 20
SEGMENT_ZHONGSHU_STEP_FORMED = 6
SEGMENT_ZHONGSHU_STEP_NONE = 2

DRAW_BI = True
DRAW_SEGMENT = True
DRAW_BI_ZHONGSHU = True
DRAW_SEGMENT_ZHONGSHU = False

ZHONGSHU_TREND_THRESHOLD = 1.0
ZHONGSHU_MIN_OVERLAP_RATIO = 0.25
ENABLE_TREND_FILTER = True

# ============================================

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import os

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

def load_stock_data_from_csv(csv_filename="600011_daily.csv"):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(script_dir, csv_filename)
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"数据文件不存在: {csv_path}")
    df = pd.read_csv(csv_path)
    df['date'] = pd.to_datetime(df['date'])
    print(f"加载 {len(df)} 条K线数据")
    return df

def plot_candlestick(ax, df, width=0.6):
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
            if low[i] == min(low[i-temp_window:i+temp_window:i+temp_window+1]):
                return (last_idx, i, last_price, low[i], 'down')
    return None

def find_segments_by_feature_sequence(bi_points, min_bi_count=MIN_BI_COUNT):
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

# =============================================================================
# ✅ 新增：提取笔中枢列表（供评分使用）
# =============================================================================
def get_bi_zhongshu_list(bi_points, span=ZHONGSHU_SPAN, use_trend_filter=ENABLE_TREND_FILTER):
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
    zs_list = get_bi_zhongshu_list(bi_points)
    for idx, (s, e, zl, zh) in enumerate(zs_list):
        rect = patches.Rectangle((s, zl), e-s, zh-zl,
                                 edgecolor='#ffaa00', facecolor='#ffaa00', alpha=0.3, lw=2, zorder=0)
        ax.add_patch(rect)
        ax.text((s+e)/2, zh, f'中枢{idx+1}', color='white', fontsize=9, ha='center', zorder=5)

def draw_segment_zhongshu(ax, segments):
    return

# =============================================================================
# ✅ 新增：缠论结构评分系统（-100 ~ +100）
# =============================================================================
def calculate_chanlun_score(df, bi_points, segments, zs_list):
    n = len(df)
    close = df['close'].values

    score_bi = np.zeros(n)
    score_seg = np.zeros(n)
    score_zs = np.zeros(n)
    score_strength = np.zeros(n)

    # 1) 笔方向 (-25 ~ +25)
    for i in range(len(bi_points)-1):
        x1, y1, t1 = bi_points[i]
        x2, y2, t2 = bi_points[i+1]
        val = 25 if (t1 == 'bottom' and t2 == 'top') else -25
        score_bi[x1:x2+1] = val

    # 2) 线段方向 (-25 ~ +25)
    for (x1, x2, y1, y2, d) in segments:
        score_seg[x1:x2+1] = 25 if d == 'up' else -25

    # 3) 中枢位置 (-25 ~ +25)
    for i in range(n):
        c = close[i]
        pos = 0.0
        for (zs, ze, zl, zh) in reversed(zs_list):
            if i >= zs:
                if c > zh:
                    pos = 25.0
                elif c < zl:
                    pos = -25.0
                else:
                    pos = 0.0
                break
        score_zs[i] = pos

    # 4) 突破力度 (-25 ~ +25)
    for i in range(5, n):
        sl = max(0, i-10)
        ma = close[sl:i+1].mean()
        slope = (close[i] - close[sl]) / (i-sl+1e-9)
        score_strength[i] = np.clip(slope * 1000, -25, 25)

    total = score_bi + score_seg + score_zs + score_strength
    return total, score_bi, score_seg, score_zs, score_strength

# =============================================================================
# ✅ 绘图：主图 + 评分副图
# =============================================================================
def draw_chart_with_score(ax1, ax2, df, bi_points, segments, zs_list, score_tuple, temp_bi=None):
    # 主图
    plot_candlestick(ax1, df)
    if DRAW_BI:
        for i in range(len(bi_points)-1):
            x1,y1,t1 = bi_points[i]
            x2,y2,t2 = bi_points[i+1]
            ax1.plot([x1,x2],[y1,y2],'#0080ff',lw=2,zorder=3)
            ax1.scatter(x1,y1,c='red'if t1=='top'else'green',s=40,zorder=4,ec='w')
            ax1.scatter(x2,y2,c='red'if t2=='top'else'green',s=40,zorder=4,ec='w')
    if DRAW_SEGMENT:
        for seg in segments:
            x1,x2,y1,y2,d = seg
            ax1.plot([x1,x2],[y1,y2],'#ffff00',lw=3,zorder=5)
            ax1.scatter([x1,x2],[y1,y2],c='orange',s=80,zorder=6,ec='w')
    if DRAW_BI_ZHONGSHU:
        draw_bi_zhongshu(ax1, bi_points)

    ax1.set_title('缠论主图：K线+笔+线段+笔中枢', color='white', fontsize=14)
    ax1.tick_params(colors='white')
    ax1.grid(alpha=0.2)
    pr = df['high'].max() - df['low'].min()
    ax1.set_ylim(df['low'].min()-pr*0.05, df['high'].max()+pr*0.05)

    # 评分副图
    total, s_bi, s_seg, s_zs, s_str = score_tuple
    x = np.arange(len(df))
    ax2.plot(x, s_bi, '#0088ff', lw=1.5, label='笔方向')
    ax2.plot(x, s_seg, '#ffff00', lw=1.5, label='线段方向')
    ax2.plot(x, s_zs, '#ffaa00', lw=1.5, label='中枢位置')
    ax2.plot(x, s_str, '#00ffff', lw=1.5, label='突破力度')
    ax2.plot(x, total, '#ff2222', lw=4, label='总分（粗红线）')
    ax2.axhline(0, color='gray', ls='--', lw=1)
    ax2.set_ylim(-105, 105)
    ax2.set_title('结构评分（-100~+100，0=多空分界）', color='white', fontsize=12)
    ax2.legend(loc='upper left', fontsize=9)
    ax2.tick_params(colors='white')
    ax2.grid(alpha=0.2)

def analyze_and_plot(df):
    bi_points = find_bi_points(df)
    segments = find_segments_by_feature_sequence(bi_points)
    zs_list = get_bi_zhongshu_list(bi_points)
    score_tuple = calculate_chanlun_score(df, bi_points, segments, zs_list)

    fig = plt.figure(figsize=(16,12), facecolor='black')
    ax1 = fig.add_subplot(2,1,1)
    ax2 = fig.add_subplot(2,1,2)
    ax1.set_facecolor('black')
    ax2.set_facecolor('black')

    draw_chart_with_score(ax1, ax2, df, bi_points, segments, zs_list, score_tuple)
    plt.tight_layout()
    plt.savefig('chanlun_score.png', dpi=150, bbox_inches='tight', facecolor='black')
    plt.show()

if __name__ == "__main__":
    df = load_stock_data_from_csv("600011_daily.csv")
    analyze_and_plot(df)