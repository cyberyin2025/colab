"""
zspf_4.py - 缠论中枢结构评分系统 v4.0 (桌面GUI版)
基于 DeepSeek 缠论中枢结构量化评估方案实现
使用 finplot 提供交互式K线图（支持鼠标滚轮缩放、拖拽平移）

功能：
1. 从 DuckDB 数据库读取股票日线数据
2. 实时计算笔、线段、中枢
3. V3版评分：笔结构评分(100分制) + 线段结构评分(100分制) = 总分(0-110分)
4. 交互式GUI：鼠标滚轮缩放、拖拽平移、十字光标显示信息
5. 双图显示：主图（K线+笔+线段+中枢）+ 副图（评分曲线）

作者：AI Assistant
日期：2026-03-29
版本：v4.0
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
    # 如果无法导入，使用默认路径
    def get_db_path():
        return 'd:/myproject/mytrade/data/database/finance_data.duckdb'

import duckdb

# ============================================
# 核心可调参数
# ============================================
FENXING_WINDOW = 2  # 分型窗口大小
MIN_BI_COUNT = 4    # 最小笔数

# 中枢识别参数
ZHONGSHU_SPAN = 5
ZHONGSHU_STEP_FORMED = 6
ZHONGSHU_STEP_NONE = 2
ZHONGSHU_TREND_THRESHOLD = 1.0
ZHONGSHU_MIN_OVERLAP_RATIO = 0.25
ENABLE_TREND_FILTER = True

# ============================================
# 缠论核心计算函数（从zspf_3复制）
# ============================================

def find_bi_points(df: pd.DataFrame, window: int = FENXING_WINDOW) -> List[Tuple]:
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


def find_segments_by_feature_sequence(bi_points: List, min_bi_count: int = MIN_BI_COUNT) -> List[Tuple]:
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


def get_bi_zhongshu_list(bi_points: List, span: int = ZHONGSHU_SPAN) -> List[Tuple]:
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
        
        if valid and xs > last_end:
            zs_list.append((xs, xe, zl, zh))
            last_end = xe
            i += ZHONGSHU_STEP_FORMED
        else:
            i += ZHONGSHU_STEP_NONE
    
    return zs_list


# ============================================
# V3版评分计算函数（从zspf_3复制）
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


def calculate_bi_structure_score(bi_points: List, close: np.ndarray, n: int) -> np.ndarray:
    """计算笔结构评分（内部0-100分，加权后0-60分）"""
    score = np.zeros(n)
    
    if len(bi_points) < 4:
        return score
    
    for i in range(n):
        current_bi_idx = -1
        for j in range(len(bi_points) - 1):
            if bi_points[j][0] <= i <= bi_points[j+1][0]:
                current_bi_idx = j
                break
        
        if current_bi_idx < 3:
            continue
        
        p0, p1, p2, p3 = bi_points[current_bi_idx-3:current_bi_idx+1]
        
        if p3[2] == 'top':
            H1, L1 = p3[1], p2[1]
        else:
            H1, L1 = p2[1], p3[1]
        
        if p1[2] == 'top':
            H2, L2 = p1[1], p0[1]
        else:
            H2, L2 = p0[1], p1[1]
        
        if H1 > H2 and L1 >= L2:
            structure_score = 70
        elif H1 > H2 and L1 < L2:
            structure_score = 50
        elif H1 <= H2 and L1 >= L2:
            structure_score = 30
        else:
            structure_score = 0
        
        highest = max(H1, H2)
        lowest = min(L1, L2)
        position_score = calculate_price_position_score(close[i], highest, lowest)
        
        total_internal = structure_score + position_score
        score[i] = total_internal * 0.6
    
    return score


def get_segment_weight(segment_count: int) -> float:
    """根据线段数量返回权重系数"""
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
    """计算线段结构评分（内部0-100分，加权后0-50分）"""
    score = np.zeros(n)
    segment_count = len(segments)
    
    if segment_count == 0:
        return score
    
    weight = get_segment_weight(segment_count)
    
    for i in range(n):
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
        
        if segment_count >= 3 and current_seg_idx >= 2:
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
        
        if segment_count >= 2 and current_seg_idx >= 1:
            highest = max(segments[current_seg_idx-1][2], segments[current_seg_idx-1][3])
            lowest = min(segments[current_seg_idx-1][2], segments[current_seg_idx-1][3])
        elif segment_count >= 1:
            highest = max(segments[0][2], segments[0][3])
            lowest = min(segments[0][2], segments[0][3])
        else:
            highest = lowest = close[i]
        
        position_score = calculate_price_position_score(close[i], highest, lowest)
        
        total_internal = structure_score + position_score
        score[i] = total_internal * weight
    
    return score


def calculate_all_scores_v3(df: pd.DataFrame, bi_points: List, segments: List) -> Dict[str, np.ndarray]:
    """V3版评分计算"""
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

def load_stock_data_from_db(code: str, days: int = 200) -> pd.DataFrame:
    """从数据库加载股票数据"""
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
        result = conn.execute(query, [db_code, days]).fetchall()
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
# 主程序
# ============================================

def main():
    if not FINPLOT_AVAILABLE:
        print("\n错误: finplot 未安装！")
        print("请运行以下命令安装: pip install finplot")
        sys.exit(1)
    
    print("=" * 80)
    print("缠论中枢结构评分系统 v4.0 (桌面GUI版)")
    print("基于 DeepSeek 缠论中枢结构量化评估方案")
    print("=" * 80)
    print("\n功能特点:")
    print("  • 鼠标滚轮：缩放K线图")
    print("  • 鼠标拖拽：平移K线图")
    print("  • 十字光标：显示详细价格信息")
    print("  • V3版评分：笔结构(100分) + 线段结构(100分) = 总分(0-110分)")
    print("=" * 80)
    
    # 输入股票代码
    print("\n请输入股票代码（默认: 600011）: ", end="")
    code_input = input().strip()
    if not code_input:
        code = "600011"
    else:
        code = code_input
    
    # 输入数据天数
    print("请输入加载天数（默认: 200）: ", end="")
    days_input = input().strip()
    if not days_input:
        days = 200
    else:
        try:
            days = int(days_input)
        except ValueError:
            days = 200
    
    print(f"\n正在加载 {code} 的 {days} 天数据...")
    df = load_stock_data_from_db(code, days)
    
    if df.empty:
        print("\n❌ 未找到数据！")
        return
    
    print(f"✅ 成功加载 {len(df)} 条数据")
    
    # 计算缠论结构
    print("\n正在计算缠论结构...")
    bi_points = find_bi_points(df)
    print(f"  找到 {len(bi_points)} 个笔端点")
    
    segments = find_segments_by_feature_sequence(bi_points)
    print(f"  找到 {len(segments)} 条线段")
    
    zs_list = get_bi_zhongshu_list(bi_points)
    print(f"  找到 {len(zs_list)} 个笔中枢")
    
    # 计算评分
    print("\n正在计算V3版评分...")
    scores = calculate_all_scores_v3(df, bi_points, segments)
    print("✅ 评分计算完成")
    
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
    
    # 创建图表
    print("\n正在打开交互式K线图...")
    print("提示：使用鼠标滚轮缩放，拖拽平移")
    
    # 创建双图布局
    ax = fplt.create_plot(f"缠论评分 - {code} K线图", 
                         init_zoom_periods=100, 
                         maximize=False, 
                         rows=2)
    
    # 主图：K线
    fplt.candlestick_ochl(df_plot[['Open', 'Close', 'High', 'Low']], ax=ax[0])
    
    # 绘制笔（蓝色线）
    for i in range(len(bi_points) - 1):
        x1, y1, t1 = bi_points[i]
        x2, y2, t2 = bi_points[i+1]
        # 转换为时间索引
        time1 = df_plot.index[x1]
        time2 = df_plot.index[x2]
        fplt.add_line((time1, y1), (time2, y2), color='#0080ff', width=2, ax=ax[0])
    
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
        # finplot 不直接支持矩形，用线段表示
        fplt.add_line((time_start, zl), (time_end, zl), color='#ffaa00', width=1, ax=ax[0])
        fplt.add_line((time_start, zh), (time_end, zh), color='#ffaa00', width=1, ax=ax[0])
    
    # 副图：评分曲线
    # 笔结构分（蓝色）
    fplt.plot(df_plot['bi_score'], color='#0088ff', width=2, ax=ax[1], label='笔结构分(0-100)')
    # 线段结构分（黄色）
    fplt.plot(df_plot['seg_score'], color='#ffff00', width=2, ax=ax[1], label='线段结构分(0-100)')
    # 总分（红色）
    fplt.plot(df_plot['total_score'], color='#ff2222', width=3, ax=ax[1], label='总分(0-110)')
    
    # 添加参考线
    fplt.add_line((df_plot.index[0], 80), (df_plot.index[-1], 80), 
                  color='#ff6666', width=1, style='--', ax=ax[1])  # 80分线
    fplt.add_line((df_plot.index[0], 50), (df_plot.index[-1], 50), 
                  color='white', width=1, style='--', ax=ax[1])    # 50分线
    fplt.add_line((df_plot.index[0], 30), (df_plot.index[-1], 30), 
                  color='#66ff66', width=1, style='--', ax=ax[1])  # 30分线
    
    # 添加十字光标信息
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
    
    # 输出统计
    print(f"\n{'='*60}")
    print("V3版评分统计:")
    print(f"{'='*60}")
    print(f"  总分范围: {scores['total'].min():.1f} ~ {scores['total'].max():.1f} (满分110)")
    print(f"  最新总分: {scores['total'][-1]:.1f}")
    print(f"  笔结构分: {scores['bi_raw'][-1]:.1f} (满分100)")
    print(f"  线段结构分: {scores['seg_raw'][-1]:.1f} (满分100)")
    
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


if __name__ == "__main__":
    main()
