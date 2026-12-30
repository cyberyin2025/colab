"""
chanlun5_1 - 终极版：自适应类中枢 + 一/二/三类买卖点自动标注
"""

# ============================================
# 【全局可调参数 —— 全部集中在这里】
# ============================================
# 笔识别
FENXING_WINDOW = 2

# 线段识别
MIN_BI_COUNT = 4

# 传统中枢开关
DRAW_BI_ZHONGSHU = False
DRAW_SEGMENT_ZHONGSHU = False

# 类中枢总开关
DRAW_LIKE_ZHONGSHU = True

# -------------------------
# 【类中枢 · 可调参数】
# -------------------------
ADAPTIVE_MIN_WINDOW = 5          # 中枢最小宽度（K线）
ADAPTIVE_MAX_WINDOW = 120        # 中枢最大宽度（防止无限长）
ADAPTIVE_BI_GAP = 1              # 新中枢与上一中枢至少间隔几笔（1=隔1笔）
ADAPTIVE_TREND_FILTER = 0.65     # 趋势强度过滤（越大越宽松，越小越严格）
ADAPTIVE_STD_FILTER = 0.09       # 波动分散度过滤（越大越宽松）
ADAPTIVE_MIN_HEIGHT_RATIO = 0.1  # 中枢最小高度比例
ADAPTIVE_TR_BREAK = 1.8          # 波幅放大几倍判定突破
ADAPTIVE_BODY_BREAK = 3.5        # K线实体几倍判定大阳线/大阴线突破

# -------------------------
# 【买卖点显示开关】
# -------------------------
SHOW_BUY_SELL_POINTS = True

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
            if low[i] == min(low[i-temp_window:i+temp_window+1]):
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

def draw_bi_zhongshu(ax, bi_points, span=5, step_formed=6, step_none=2):
    if len(bi_points) < 6:
        return
    last_zs_end = -1
    zs_count = 0
    i = 0
    while i <= len(bi_points) - 6:
        if bi_points[i][2] == 'bottom':
            low1, high1 = bi_points[i][1], bi_points[i+1][1]
        else:
            high1, low1 = bi_points[i][1], bi_points[i+1][1]
        if bi_points[i+1][2] == 'bottom':
            low2, high2 = bi_points[i+1][1], bi_points[i+2][1]
        else:
            high2, low2 = bi_points[i+1][1], bi_points[i+2][1]
        if bi_points[i+2][2] == 'bottom':
            low3, high3 = bi_points[i+2][1], bi_points[i+3][1]
        else:
            high3, low3 = bi_points[i+2][1], bi_points[i+3][1]
        zs_low = max(low1, low2, low3)
        zs_high = min(high1, high2, high3)
        x_start = bi_points[i][0]
        x_end = bi_points[i+3][0]
        if zs_high > zs_low and x_end - x_start > span:
            if x_start > last_zs_end:
                rect = patches.Rectangle(
                    (x_start, zs_low), x_end - x_start, zs_high - zs_low,
                    edgecolor='#ffaa00', facecolor='#ffaa00', alpha=0.3, linewidth=2, zorder=0
                )
                ax.add_patch(rect)
                zs_count +=1
                ax.text(x_start + (x_end-x_start)/2, zs_high, f'中枢{zs_count}', ha='center', fontsize=9, color='white', zorder=5)
                last_zs_end = x_end
                i += step_formed
            else:
                i += step_none
        else:
            i += step_none

def draw_segment_zhongshu(ax, segments, span=20, step_formed=6, step_none=2):
    if not segments or len(segments) <3:
        return
    last_seg_zs_end = -1
    seg_zs_count =0
    j=0
    while j <= len(segments)-3:
        seg1 = segments[j]
        seg2 = segments[j+1]
        seg3 = segments[j+2]
        if seg1[4] == 'up':
            seg_low1, seg_high1 = seg1[2], seg1[3]
        else:
            seg_high1, seg_low1 = seg1[2], seg1[3]
        if seg2[4] == 'up':
            seg_low2, seg_high2 = seg2[2], seg2[3]
        else:
            seg_high2, seg_low2 = seg2[2], seg2[3]
        if seg3[4] == 'up':
            seg_low3, seg_high3 = seg3[2], seg3[3]
        else:
            seg_high3, seg_low3 = seg3[2], seg3[3]
        seg_zs_low = max(seg_low1, seg_low2, seg_low3)
        seg_zs_high = min(seg_high1, seg_high2, seg_high3)
        seg_x_start = seg1[0]
        seg_x_end = seg3[1]
        if seg_zs_high > seg_zs_low and seg_x_end - seg_x_start > span:
            if seg_x_start > last_seg_zs_end:
                rect = patches.Rectangle(
                    (seg_x_start, seg_zs_low), seg_x_end - seg_x_start, seg_zs_high - seg_zs_low,
                    edgecolor='#ff00ff', facecolor='#ff00ff', alpha=0.2, linewidth=2, zorder=0
                )
                ax.add_patch(rect)
                seg_zs_count +=1
                ax.text(seg_x_start + (seg_x_end-seg_x_start)/2, seg_zs_high, f'线段中枢{seg_zs_count}', ha='center', fontsize=9, color='white', zorder=5)
                last_seg_zs_end = seg_x_end
                j += step_formed
            else:
                j += step_none
        else:
            j += step_none

# ==============================================
# 【终极版】自适应类中枢 + 按笔间隔 + 动态窗口
# ==============================================
def draw_adaptive_like_zhongshu(ax, df, bi_points):
    n = len(df)
    if len(bi_points) < 3 or not DRAW_LIKE_ZHONGSHU:
        return []

    bi_idx_list = [b[0] for b in bi_points]
    bi_type_list = [b[2] for b in bi_points]
    bi_price_list = [b[1] for b in bi_points]

    zs_list = []
    last_end_bi_idx = -999
    i = 0

    while i < n:
        # 按笔间隔
        curr_bi_idx = -1
        for j, idx in enumerate(bi_idx_list):
            if idx <= i:
                curr_bi_idx = j
            else:
                break
        if curr_bi_idx < last_end_bi_idx + ADAPTIVE_BI_GAP:
            i += 1
            continue

        start_i = i
        best_end = start_i + ADAPTIVE_MIN_WINDOW
        breakout = False

        for w in range(ADAPTIVE_MIN_WINDOW, ADAPTIVE_MAX_WINDOW + 1):
            end_cand = start_i + w
            if end_cand >= n:
                end_cand = n-1
                break
            slc = df.iloc[start_i:end_cand]
            if len(slc) < 5:
                continue

            tr = []
            high = slc['high'].values
            low = slc['low'].values
            close = slc['close'].values
            for j in range(1, len(slc)):
                tr.append(max(high[j]-low[j], abs(high[j]-close[j-1]), abs(low[j]-close[j-1])))
            if len(tr) < 3:
                continue
            avg_tr = np.mean(tr)
            last_tr = np.mean(tr[-5:]) if len(tr)>=5 else avg_tr

            # 突破条件
            if last_tr > avg_tr * ADAPTIVE_TR_BREAK:
                breakout = True
                best_end = end_cand
                break
            # 大K线
            idx_now = end_cand
            body = abs(df['close'].iloc[idx_now] - df['open'].iloc[idx_now])
            avg_body = np.mean(abs(df['close']-df['open']))
            if body > avg_body * ADAPTIVE_BODY_BREAK:
                breakout = True
                best_end = end_cand
                break

        end_i = best_end
        if end_i - start_i < 5:
            i = end_i +1
            continue

        slc = df.iloc[start_i:end_i]
        high = slc['high'].values
        low = slc['low'].values
        close = slc['close'].values
        total_r = high.max() - low.min()
        trend = abs(close[-1] - close[0]) / (total_r + 1e-9)
        if trend > ADAPTIVE_TREND_FILTER:
            i = end_i+1
            continue
        std_ratio = np.std(close) / (close.mean() + 1e-9)
        if std_ratio > ADAPTIVE_STD_FILTER:
            i = end_i+1
            continue

        prices = np.concatenate([low, high, close])
        zlow = np.percentile(prices,25)
        zhigh = np.percentile(prices,75)
        if zhigh - zlow < total_r * ADAPTIVE_MIN_HEIGHT_RATIO:
            i = end_i+1
            continue

        # 绘制
        rect = patches.Rectangle((start_i,zlow), end_i-start_i, zhigh-zlow,
                                 edgecolor='cyan',facecolor='cyan',alpha=0.3,linewidth=2,zorder=0)
        ax.add_patch(rect)
        cnt = len(zs_list)+1
        ax.text((start_i+end_i)/2,zhigh,f'类中枢{cnt}',color='cyan',fontsize=9,ha='center',zorder=5)
        zs_list.append((start_i,end_i,zlow,zhigh))

        # 更新笔位置
        for j, idx in enumerate(bi_idx_list):
            if idx <= end_i:
                last_end_bi_idx = j
            else:
                break
        i = end_i +1

    return zs_list

# ==============================================
# 【新增】一/二/三类 买卖点标注
# ==============================================
def draw_buy_sell_points(ax, df, bi_points, zs_list):
    """
    【最严格缠论版】买卖点标注
    严格定义：
    1买：下跌背驰新低拐点
    2买：1买后反弹，回踩不创新低
    3买：突破中枢上沿ZG后，回踩低点 > ZG（完全不进中枢）
    1卖：上涨背驰新高拐点
    2卖：1卖后回调，反弹不创新高
    3卖：跌破中枢下沿ZD后，反抽高点 < ZD（完全不进中枢）
    """
    if not SHOW_BUY_SELL_POINTS or len(bi_points) < 3 or len(zs_list) == 0:
        return

    bi_idx_list = [b[0] for b in bi_points]
    bi_price_list = [b[1] for b in bi_points]
    bi_type_list = [b[2] for b in bi_points]

    # 遍历每一个中枢，按结构找严格买卖点
    for zs in zs_list:
        zs_start, zs_end, zs_low, zs_high = zs

        # 只处理中枢结束之后的笔（中枢右侧结构）
        for i in range(len(bi_points)):
            b_idx, b_p, b_t = bi_points[i]
            if b_idx < zs_end:
                continue  # 只看中枢右边
            if i >= len(bi_points) - 1:
                continue

            # ==============================================
            # 【最严格 3买】
            # 条件：
            # 1. 底分型
            # 2. 低点 > 中枢上沿 zs_high
            # 3. 之前有突破中枢上沿的动作
            # ==============================================
            if b_t == 'bottom':
                # 严格3买：回踩低点 > 中枢上沿
                if b_p > zs_high:
                    # 验证前面确实突破过中枢上沿
                    has_break_up = False
                    for j in range(max(0, i-3), i):
                        if j < len(bi_points) and bi_price_list[j] > zs_high:
                            has_break_up = True
                            break
                    if has_break_up:
                        ax.scatter(b_idx, b_p, color='darkorange', s=130, marker='^', zorder=10)
                        ax.text(b_idx, b_p - 0.3, '3买', color='darkorange', fontsize=12, ha='center', weight='bold')

                # 2买：回踩不创新低（在中枢附近、不新低即可）
                if i > 0:
                    prev_b_p = bi_price_list[i-1]
                    if b_p >= prev_b_p * 0.98 and b_p < zs_high:
                        ax.scatter(b_idx, b_p, color='red', s=110, marker='^', zorder=9)
                        ax.text(b_idx, b_p - 0.25, '2买', color='red', fontsize=11, ha='center', weight='bold')

                # 1买：新低背驰点
                is_new_low = True
                for j in range(max(0, i-5), i):
                    if j < len(bi_points) and bi_price_list[j] <= b_p:
                        is_new_low = False
                        break
                if is_new_low and b_p < zs_low:
                    ax.scatter(b_idx, b_p, color='magenta', s=140, marker='o', zorder=11)
                    ax.text(b_idx, b_p - 0.4, '1买', color='magenta', fontsize=12, ha='center', weight='bold')

            # ==============================================
            # 【最严格 3卖】
            # 条件：
            # 1. 顶分型
            # 2. 高点 < 中枢下沿 zs_low
            # 3. 之前有跌破中枢下沿的动作
            # ==============================================
            if b_t == 'top':
                # 严格3卖：反抽高点 < 中枢下沿
                if b_p < zs_low:
                    # 验证前面确实跌破过中枢下沿
                    has_break_down = False
                    for j in range(max(0, i-3), i):
                        if j < len(bi_points) and bi_price_list[j] < zs_low:
                            has_break_down = True
                            break
                    if has_break_down:
                        ax.scatter(b_idx, b_p, color='purple', s=130, marker='v', zorder=10)
                        ax.text(b_idx, b_p + 0.3, '3卖', color='purple', fontsize=12, ha='center', weight='bold')

                # 2卖：反弹不创新高
                if i > 0:
                    prev_b_p = bi_price_list[i-1]
                    if b_p <= prev_b_p * 1.02 and b_p > zs_low:
                        ax.scatter(b_idx, b_p, color='green', s=110, marker='v', zorder=9)
                        ax.text(b_idx, b_p + 0.25, '2卖', color='green', fontsize=11, ha='center', weight='bold')

                # 1卖：新高背驰点
                is_new_high = True
                for j in range(max(0, i-5), i):
                    if j < len(bi_points) and bi_price_list[j] >= b_p:
                        is_new_high = False
                        break
                if is_new_high and b_p > zs_high:
                    ax.scatter(b_idx, b_p, color='blue', s=140, marker='o', zorder=11)
                    ax.text(b_idx, b_p + 0.4, '1卖', color='blue', fontsize=12, ha='center', weight='bold')
                    
# ==============================================
# 绘图主函数
# ==============================================
def draw_chart(ax, df, bi_points, segments, zs_list, title_suffix, temp_bi=None):
    plot_candlestick(ax, df)
    for i in range(len(bi_points)-1):
        x1,y1,t1 = bi_points[i]
        x2,y2,t2 = bi_points[i+1]
        ax.plot([x1,x2],[y1,y2],color='#0080ff',linewidth=2,zorder=3)
        ax.scatter(x1,y1,c='red'if t1=='top'else'green',s=40,zorder=4,edgecolors='white')
        ax.scatter(x2,y2,c='red'if t2=='top'else'green',s=40,zorder=4,edgecolors='white')
    if temp_bi:
        x1,x2,y1,y2,ty = temp_bi
        ax.plot([x1,x2],[y1,y2],color='#0080ff',linewidth=2,zorder=3)
    for seg in segments:
        x1,x2,y1,y2,d = seg
        ax.plot([x1,x2],[y1,y2],color='#ffff00',linewidth=3,zorder=5)
        ax.scatter(x1,y1,c='orange',s=80,zorder=6,edgecolors='white')
        ax.scatter(x2,y2,c='orange',s=80,zorder=6,edgecolors='white')
    if DRAW_BI_ZHONGSHU:
        draw_bi_zhongshu(ax, bi_points)
    if DRAW_SEGMENT_ZHONGSHU:
        draw_segment_zhongshu(ax, segments)
    
    # 买卖点
    draw_buy_sell_points(ax, df, bi_points, zs_list)

    ax.set_title(f'缠论终极版 - {title_suffix}', fontsize=14, color='white')
    ax.set_xlabel('K线', color='white')
    ax.set_ylabel('价格', color='white')
    ax.tick_params(colors='white')
    ax.grid(alpha=0.2)
    pr = df['high'].max() - df['low'].min()
    ax.set_ylim(df['low'].min()-pr*0.05, df['high'].max()+pr*0.05)

def analyze_and_plot(df):
    bi_points = find_bi_points(df)
    segments = find_segments_by_feature_sequence(bi_points)
    temp_bi = find_temporary_bi(bi_points, df)
    
    fig, ax = plt.subplots(figsize=(16,10),facecolor='black')
    ax.set_facecolor('black')
    
    zs_list = draw_adaptive_like_zhongshu(ax, df, bi_points)
    draw_chart(ax, df, bi_points, segments, zs_list, '自适应类中枢 + 买卖点', temp_bi)
    
    plt.tight_layout()
    plt.savefig('chanlun_final.png',dpi=150,bbox_inches='tight',facecolor='black')
    plt.show()
    return bi_points, segments, zs_list

if __name__ == "__main__":
    try:
        df = load_stock_data_from_csv("600011_daily.csv")
        bi, seg, zs = analyze_and_plot(df)
        print(f"笔：{len(bi)}，线段：{len(seg)}，类中枢：{len(zs)}")
    except Exception as e:
        print(f"错误：{e}")
        import traceback
        traceback.print_exc()