"""
chanlun5_1 - 改进版缠论分析
- 使用3根K线画笔（更敏感）
- 使用最高价/最低价（更准确）
- 两种线段画法对比
数据来源: 600011_daily.csv

## 缠论核心概念定义

### 1. 笔（Bi）的形成逻辑
- **基础构件**：顶分型 + 底分型交替连接
- **分型确认**：使用FENXING_WINDOW根K线确认（当前=2）
  - 顶分型：最高价是前后window根K线范围内的最大值
  - 底分型：最低价是前后window根K线范围内的最小值
- **交替过滤**：顶底必须交替出现（顶→底→顶→底...）
- **连续性**：笔端点按时间顺序连接

### 2. 线段（Segment）的形成逻辑
- **构成基础**：至少3笔构成一个线段
- **特征序列**：
  - 上涨线段（从底开始）：取所有顶作为特征点
  - 下跌线段（从顶开始）：取所有底作为特征点
- **分型判断**：特征序列形成分型时线段结束
  - 顶分型：中间点 >= 左边 或 中间点 >= 右边
  - 底分型：中间点 <= 左边 或 中间点 <= 右边
- **包含处理**：保留更极端的点，所有特征点都添加

### 3. 中枢（Zhongshu）的形成逻辑
- **构成基础**：连续3笔的价格重叠区间
- **重叠区间计算**：
  - 中枢高点 ZG = min(三笔的高点)  
  - 中枢低点 ZD = max(三笔的低点)
  - 必须有 ZG > ZD（有实际重叠）
- **时间跨度**：三笔的时间跨度必须 > ZHONGSHU_SPAN根K线
- **连续性**：必须是连续的三笔（笔1→笔2→笔3）

## 可调参数说明（笔识别）

| 参数 | 当前值 | 可调方向 | 影响 |
|------|--------|----------|------|
| 分型窗口大小 | 2 | 可降低到1或增加到3 | 窗口越小越容易形成分型 |
| 分型比较方式 | == max/min | 可改为 >= max/min | 相对极值也认可 |
| 顶底交替过滤 | 严格交替 | 可添加间隔检查 | 保留更多分型点 |
| 笔的间隔要求 | 无 | 可添加最小K线间隔 | 确保笔的有效性 |
| 边界处理 | 忽略边界 | 可处理边界情况 | 包含首尾K线 |
| 临时笔绘制 | 已添加 | 可调整触发条件 | 显示未完成的方向 |

## 可调参数说明（线段识别）

| 参数 | 当前值 | 可调方向 | 影响 |
|------|--------|----------|------|
| 最小笔数 | 4 | 可降低到3 | 更容易进入线段识别逻辑 |
| 特征序列取点 | 所有笔 | 可改为奇数笔 | 奇数笔更严格，所有笔更宽松 |
| 包含关系 | 放宽（保留并添加） | 可进一步取消 | 保留更多特征点 |
| 分型条件 | >= / <= (or) | 可改为 > / < (and) | or更宽松，and更严格 |
| 特征序列长度 | 3 | 不能降低 | 形成分型的最低要求 |

## 可调参数说明（元素绘制开关）

| 参数 | 当前值 | 可调方向 | 影响 |
|------|--------|----------|------|
| DRAW_BI | True | 可改为False | 是否绘制笔（蓝色线） |
| DRAW_SEGMENT | True | 可改为False | 是否绘制线段（黄色线） |
| DRAW_BI_ZHONGSHU | True | 可改为False | 是否绘制笔中枢（橙色框） |
| DRAW_SEGMENT_ZHONGSHU | False | 可改为True | 是否绘制线段中枢（紫色框） |

## 可调参数说明（笔中枢识别）

| 参数 | 当前值 | 可调方向 | 影响 |
|------|--------|----------|------|
| 最小笔数 | 6 | 可降低到3或4 | 更容易形成中枢 |
| 时间跨度 | 5 | 可降低或取消 | 更容易形成中枢 |
| 重叠判断 | 严格 > | 可改为 >= | 允许边界重合 |
| 形成后步进 | 6 | 可改为2 | 形成中枢后跳过的端点数（6=跳过三笔） |
| 未形成步进 | 2 | 可改为其他 | 未形成中枢时跳过的端点数（2=下一组三笔） |
| 趋势过滤 | 1.0 | 可调整 | 趋势强度阈值，越大越宽松（借鉴缠论4） |
| 重叠占比 | 0.25 | 可调整 | 最小重叠区占比，越大越严格 |
| 过滤开关 | True | 可改为False | 是否启用趋势过滤（方案四） |

## 可调参数说明（线段中枢识别）

| 参数 | 当前值 | 可调方向 | 影响 |
|------|--------|----------|------|
| 最小区段数 | 3 | 不能降低 | 线段中枢至少需要3个线段 |
| 最小区段数 | 3 | 不能降低 | 线段中枢至少需要3个线段 |
| 时间跨度 | 20 | 可降低或取消 | 跨度越大，线段中枢越稳定 |
| 重叠判断 | 严格 > | 可改为 >= | 允许边界重合 |
| 形成后步进 | 6 | 可改为2 | 形成线段中枢后跳过的端点数 |
| 未形成步进 | 2 | 可改为其他 | 未形成线段中枢时跳过的端点数 |

## 当前已调节的参数
1. ✅ 特征序列取点：从奇数笔改为所有笔
2. ✅ 分型条件：从 and 放宽为 or
3. ✅ 包含关系：从跳过改为保留并添加
4. ✅ 中枢区间：从端点极值改为三笔重叠区间
5. ✅ 临时笔：已添加，使用正常笔样式
6. ✅ 中枢步进：添加可配置参数
7. ✅ 线段中枢：已添加，使用紫色框

## 待调节参数
- 分型窗口：当前2，可根据需要调整
- 最小笔数：当前4，可降低到3
- 中枢跨度：当前5，可根据需要调整
- 线段中枢跨度：当前20，可根据需要调整
"""

# ============================================
# 核心可调参数（后续可移到配置文件）
# ============================================

# 笔识别参数
FENXING_WINDOW = 2  # 分型窗口大小：确认分型所需的左右K线数量

# 线段识别参数
MIN_BI_COUNT = 4    # 最小笔数：进入线段识别所需的最低笔端点数量

# 中枢识别参数（笔中枢）
ZHONGSHU_SPAN = 5   # 中枢时间跨度：三笔时间跨度必须大于此值（单位：K线根数）
ZHONGSHU_STEP_FORMED = 6   # 形成中枢后的步进：跳过已用的三笔（6个端点）
ZHONGSHU_STEP_NONE = 2     # 未形成中枢时的步进：检查下一组三笔（2个端点）

# 线段中枢识别参数
SEGMENT_ZHONGSHU_SPAN = 20  # 线段中枢时间跨度：三个线段跨度必须大于此值（单位：K线根数）
SEGMENT_ZHONGSHU_STEP_FORMED = 6   # 形成线段中枢后的步进：跳过已用的三个线段（6个端点）
SEGMENT_ZHONGSHU_STEP_NONE = 2     # 未形成线段中枢时的步进：检查下一组三个线段（2个端点）

# 元素绘制开关（控制是否在图上显示）
DRAW_BI = True               # 是否绘制笔（蓝色线）
DRAW_SEGMENT = True          # 是否绘制线段（黄色线）
DRAW_BI_ZHONGSHU = True      # 是否绘制笔中枢（橙色框）
DRAW_SEGMENT_ZHONGSHU = False # 是否绘制线段中枢（紫色框）

# 中枢质量过滤参数（方案四：借鉴缠论4的趋势过滤）
# 
# 【方案四说明】
# 核心思想：过滤掉强趋势中的顺势调整，只保留真正的震荡密集区
# 
# 判断逻辑：
# 1. 基本条件：三笔必须有价格重叠（传统缠论要求）
# 2. 趋势过滤：计算三笔中点的趋势强度 = |第3笔中点 - 第1笔中点| / 重叠区高度
#    - 如果趋势强度 > 阈值，认为是顺势调整，不形成中枢
# 3. 质量过滤：计算重叠区占比 = 重叠区高度 / 三笔总高度
#    - 如果占比 < 最小占比，认为是弱势重叠，不形成中枢
#
# 参数调节：
# - ZHONGSHU_TREND_THRESHOLD: 越大越宽松（容易形成中枢），越小越严格
# - ZHONGSHU_MIN_OVERLAP_RATIO: 越大越严格，越小越宽松
# - ENABLE_TREND_FILTER: False时关闭过滤，与传统逻辑一致
#
ZHONGSHU_TREND_THRESHOLD = 1.0    # 趋势强度阈值，超过此值认为是强趋势（不形成中枢）
ZHONGSHU_MIN_OVERLAP_RATIO = 0.25  # 最小重叠区占比，低于此值认为是顺势调整（不形成中枢）
ENABLE_TREND_FILTER = True         # 是否启用趋势过滤

# ============================================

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
    """
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(script_dir, csv_filename)
    
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"数据文件不存在: {csv_path}")
    
    df = pd.read_csv(csv_path)
    
    if df is None or len(df) == 0:
        raise Exception(f"CSV文件为空: {csv_path}")
    
    df['date'] = pd.to_datetime(df['date'])
    
    print(f"从CSV加载 {len(df)} 条K线数据")
    print(f"股票代码: 600011 (华能国际)")
    print(f"数据范围: {df['date'].iloc[0]} 到 {df['date'].iloc[-1]}")
    
    return df


def plot_candlestick(ax, df, width=0.6):
    """
    绘制K线蜡烛图（黑色背景版本）
    """
    for i in range(len(df)):
        open_price = df['open'].iloc[i]
        high_price = df['high'].iloc[i]
        low_price = df['low'].iloc[i]
        close_price = df['close'].iloc[i]
        
        # 确定颜色：涨为红色，跌为绿色
        if close_price >= open_price:
            color = '#ff4444'  # 亮红色（涨）
            edge_color = '#ff4444'
        else:
            color = '#00cc66'  # 亮绿色（跌）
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


def find_bi_points(df, window=FENXING_WINDOW):
    """找笔的端点（顶底分型交替）"""
    high = df['high'].values
    low = df['low'].values
    n = len(high)
    
    # 1. 找分型（使用可配置的K线窗口）
    peaks = []
    valleys = []
    
    for i in range(window, n - window):
        # 顶分型：最高价是前后window根K线范围内的最大值
        if high[i] == max(high[i-window:i+window+1]):
            peaks.append((i, high[i]))
        # 底分型：最低价是前后window根K线范围内的最小值
        if low[i] == min(low[i-window:i+window+1]):
            valleys.append((i, low[i]))
    
    # 2. 合并排序
    points = []
    for p in peaks:
        points.append((p[0], p[1], 'top'))
    for v in valleys:
        points.append((v[0], v[1], 'bottom'))
    points.sort(key=lambda x: x[0])
    
    # 3. 过滤：交替顶底
    filtered = []
    for p in points:
        if not filtered:
            filtered.append(p)
        elif p[2] != filtered[-1][2]:
            filtered.append(p)
    
    return filtered


def find_temporary_bi(bi_points, df):
    """
    查找临时笔（未完成笔）
    逻辑：如果最后一个正式端点后有反向分型，形成临时笔
    
    返回: (start_idx, end_idx, start_price, end_price, bi_type) 或 None
    """
    if len(bi_points) == 0:
        return None
    
    high = df['high'].values
    low = df['low'].values
    n = len(high)
    
    # 最后一个正式端点
    last_bi = bi_points[-1]
    last_idx, last_price, last_type = last_bi
    
    # 从最后一个端点之后开始查找反向分型
    # 使用较小的窗口查找临时分型
    temp_window = 2
    
    if last_type == 'bottom':
        # 最后一个端点是底，查找后面的顶分型
        for i in range(last_idx + temp_window, n - temp_window):
            if high[i] == max(high[i-temp_window:i+temp_window+1]):
                # 找到顶分型，形成临时上升笔
                return (last_idx, i, last_price, high[i], 'up')
    else:
        # 最后一个端点是顶，查找后面的底分型
        for i in range(last_idx + temp_window, n - temp_window):
            if low[i] == min(low[i-temp_window:i+temp_window+1]):
                # 找到底分型，形成临时下降笔
                return (last_idx, i, last_price, low[i], 'down')
    
    return None


def find_segments_by_feature_sequence(bi_points, min_bi_count=MIN_BI_COUNT):
    """
    基于特征序列分型的线段识别（标准缠论）
    
    核心逻辑：
    1. 线段由至少3笔构成
    2. 特征序列 = 线段中所有符合条件的笔（上涨取顶，下跌取底）
    3. 特征序列形成分型时，线段结束
    """
    if len(bi_points) < min_bi_count:
        return []
    
    segments = []
    n = len(bi_points)
    
    # 线段起点
    seg_start_idx = 0
    seg_start_price = bi_points[0][1]
    seg_start_type = bi_points[0][2]  # 'bottom' 或 'top'
    
    i = 1  # 从第1笔开始
    bi_count = 1  # 当前是第几笔（从1开始计数）
    feature_seq = []  # 特征序列
    
    while i < n:
        # 当前笔的端点
        curr_idx = bi_points[i][0]
        curr_price = bi_points[i][1]
        curr_type = bi_points[i][2]
        
        # 确定特征序列：取所有符合条件的笔（上涨取顶，下跌取底）
        is_feature_point = False
        if seg_start_type == 'bottom' and curr_type == 'top':
            is_feature_point = True  # 上涨线段，取所有顶
        elif seg_start_type == 'top' and curr_type == 'bottom':
            is_feature_point = True  # 下跌线段，取所有底
        
        if is_feature_point:
            # 处理包含关系：合并而非跳过，保留更极端的点
            if feature_seq:
                last_idx, last_price = feature_seq[-1]
                
                if seg_start_type == 'bottom':  # 上涨线段，保留更高的顶
                    if curr_price > last_price:
                        # 当前顶更高，替换前一个
                        feature_seq[-1] = (curr_idx, curr_price)
                    # 否则当前顶 <= 前顶，保留前顶，但仍添加当前点（放宽）
                    # 删除下面这行来完全取消包含过滤：
                    # bi_count += 1; i += 1; continue
                else:  # 下跌线段，保留更低的底
                    if curr_price < last_price:
                        # 当前底更低，替换前一个
                        feature_seq[-1] = (curr_idx, curr_price)
                    # 否则当前底 >= 前底，保留前底，但仍添加当前点（放宽）
            
            # 放宽后：无论是否包含，都添加当前特征点
            feature_seq.append((curr_idx, curr_price))
            
            # 检查特征序列是否形成分型（至少3个特征点）
            if len(feature_seq) >= 3:
                f1 = feature_seq[-3]
                f2 = feature_seq[-2]
                f3 = feature_seq[-1]
                
                # 上涨线段：检查顶分型（进一步放宽：中间顶 >= 左边 或 中间顶 >= 右边）
                if seg_start_type == 'bottom':
                    if f2[1] >= f1[1] or f2[1] >= f3[1]:
                        # 找到线段终点
                        end_idx = f2[0]
                        end_price = f2[1]
                        segments.append((bi_points[seg_start_idx][0], end_idx, 
                                         seg_start_price, end_price, 
                                         'up'))
                        # 开始新线段
                        for j in range(seg_start_idx, n):
                            if bi_points[j][0] == end_idx:
                                seg_start_idx = j
                                break
                        seg_start_price = bi_points[seg_start_idx][1]
                        seg_start_type = bi_points[seg_start_idx][2]
                        bi_count = 0  # 重置笔计数
                        feature_seq = []
                        i = seg_start_idx
                        continue
                
                # 下跌线段：检查底分型（进一步放宽：中间底 <= 左边 或 中间底 <= 右边）
                else:
                    if f2[1] <= f1[1] or f2[1] <= f3[1]:
                        end_idx = f2[0]
                        end_price = f2[1]
                        segments.append((bi_points[seg_start_idx][0], end_idx,
                                         seg_start_price, end_price,
                                         'down'))
                        for j in range(seg_start_idx, n):
                            if bi_points[j][0] == end_idx:
                                seg_start_idx = j
                                break
                        seg_start_price = bi_points[seg_start_idx][1]
                        seg_start_type = bi_points[seg_start_idx][2]
                        bi_count = 0  # 重置笔计数
                        feature_seq = []
                        i = seg_start_idx
                        continue
        
        bi_count += 1
        i += 1
    
    return segments


def is_valid_zhongshu_by_quality(low1, high1, low2, high2, low3, high3,
                                  trend_threshold=ZHONGSHU_TREND_THRESHOLD,
                                  min_overlap_ratio=ZHONGSHU_MIN_OVERLAP_RATIO):
    """
    判断三笔是否构成有效的震荡中枢（方案四：质量过滤）
    
    过滤逻辑：
    1. 必须有重叠（基本条件）
    2. 趋势强度不能太大（借鉴缠论4）
    3. 重叠区占比不能太小（质量检查）
    
    返回: True=有效中枢, False=无效（强趋势或顺势调整）
    """
    # 1. 计算重叠区
    zs_low = max(low1, low2, low3)
    zs_high = min(high1, high2, high3)
    
    # 无重叠，不形成中枢
    if zs_high <= zs_low:
        return False
    
    # 2. 检查趋势强度（借鉴缠论4的思想）
    # 计算三笔中点的趋势
    mid1 = (low1 + high1) / 2
    mid2 = (low2 + high2) / 2
    mid3 = (low3 + high3) / 2
    
    # 趋势强度 = 中点变化 / 重叠区高度
    trend_strength = abs(mid3 - mid1) / (zs_high - zs_low + 1e-9)
    
    # 趋势太强，认为是顺势调整，不是震荡中枢
    if trend_strength > trend_threshold:
        return False
    
    # 3. 检查重叠区质量
    overlap_height = zs_high - zs_low
    total_height = max(high1, high2, high3) - min(low1, low2, low3)
    overlap_ratio = overlap_height / (total_height + 1e-9)
    
    # 重叠区太小，认为是顺势调整
    if overlap_ratio < min_overlap_ratio:
        return False
    
    return True


def draw_bi_zhongshu(ax, bi_points, span=ZHONGSHU_SPAN, 
                     step_formed=ZHONGSHU_STEP_FORMED, 
                     step_none=ZHONGSHU_STEP_NONE,
                     use_trend_filter=ENABLE_TREND_FILTER):
    """
    绘制笔中枢（连续三笔的重叠区间 - 标准缠论，带质量过滤）
    
    参数:
        ax: matplotlib轴对象
        bi_points: 笔端点列表 [(idx, price, type), ...]
        span: 中枢时间跨度要求
        step_formed: 形成中枢后的步进
        step_none: 未形成中枢时的步进
        use_trend_filter: 是否启用趋势过滤（方案四）
    """
    if len(bi_points) < 6:
        return
    
    last_zs_end = -1
    zs_count = 0
    
    i = 0
    while i <= len(bi_points) - 6:
        # 获取连续三笔的端点（6个端点构成3笔）
        # 笔1: bi_points[i] -> bi_points[i+1]
        # 笔2: bi_points[i+1] -> bi_points[i+2]  
        # 笔3: bi_points[i+2] -> bi_points[i+3]
        
        # 笔1的高低点
        if bi_points[i][2] == 'bottom':  # 笔1从底开始
            low1, high1 = bi_points[i][1], bi_points[i+1][1]
        else:  # 笔1从顶开始
            high1, low1 = bi_points[i][1], bi_points[i+1][1]
        
        # 笔2的高低点  
        if bi_points[i+1][2] == 'bottom':  # 笔2从底开始
            low2, high2 = bi_points[i+1][1], bi_points[i+2][1]
        else:  # 笔2从顶开始
            high2, low2 = bi_points[i+1][1], bi_points[i+2][1]
        
        # 笔3的高低点
        if bi_points[i+2][2] == 'bottom':  # 笔3从底开始
            low3, high3 = bi_points[i+2][1], bi_points[i+3][1]
        else:  # 笔3从顶开始
            high3, low3 = bi_points[i+2][1], bi_points[i+3][1]
        
        # 计算三笔的重叠区间 [max(低点), min(高点)]
        zs_low = max(low1, low2, low3)   # 中枢低点：三笔低点的最高
        zs_high = min(high1, high2, high3)  # 中枢高点：三笔高点的最低
        
        # 时间范围：从第一笔开始到第三笔结束
        x_start = bi_points[i][0]      # 第一笔起点索引
        x_end = bi_points[i+3][0]      # 第三笔终点索引
        
        # 基本判断：有重叠且时间跨度足够
        if zs_high > zs_low and x_end - x_start > span:
            # 方案四：质量过滤（可选）
            is_valid = True
            if use_trend_filter:
                is_valid = is_valid_zhongshu_by_quality(
                    low1, high1, low2, high2, low3, high3,
                    ZHONGSHU_TREND_THRESHOLD, ZHONGSHU_MIN_OVERLAP_RATIO
                )
            
            if is_valid and x_start > last_zs_end:
                rect = patches.Rectangle(
                    (x_start, zs_low), x_end - x_start, zs_high - zs_low,
                    edgecolor='#ffaa00', facecolor='#ffaa00', alpha=0.3, linewidth=2,
                    zorder=0
                )
                ax.add_patch(rect)
                zs_count += 1
                ax.text(x_start + (x_end-x_start)/2, zs_high, f'中枢{zs_count}', ha='center', fontsize=9, 
                        color='white', zorder=5)
                
                last_zs_end = x_end
                i += step_formed  # 形成中枢后，跳过已用的三笔
            else:
                i += step_none  # 未通过质量检查或与上一个重叠，检查下一组
        else:
            i += step_none  # 未形成中枢，检查下一组


def draw_segment_zhongshu(ax, segments, span=SEGMENT_ZHONGSHU_SPAN,
                          step_formed=SEGMENT_ZHONGSHU_STEP_FORMED,
                          step_none=SEGMENT_ZHONGSHU_STEP_NONE):
    """
    绘制线段中枢（三个线段的重叠区间 - 高级别中枢）
    
    参数:
        ax: matplotlib轴对象
        segments: 线段列表 [(start_idx, end_idx, start_price, end_price, direction), ...]
        span: 线段中枢时间跨度要求
        step_formed: 形成线段中枢后的步进
        step_none: 未形成线段中枢时的步进
    """
    if not segments or len(segments) < 3:
        return
    
    last_seg_zs_end = -1
    seg_zs_count = 0
    
    j = 0
    while j <= len(segments) - 3:
        # 获取连续3个线段
        # seg = (start_idx, end_idx, start_price, end_price, direction)
        seg1 = segments[j]
        seg2 = segments[j+1]
        seg3 = segments[j+2]
        
        # 计算每个线段的高低点
        # 上涨线段：低点=起点，高点=终点
        # 下跌线段：高点=起点，低点=终点
        if seg1[4] == 'up':  # 上涨线段
            seg_low1, seg_high1 = seg1[2], seg1[3]
        else:  # 下跌线段
            seg_high1, seg_low1 = seg1[2], seg1[3]
        
        if seg2[4] == 'up':
            seg_low2, seg_high2 = seg2[2], seg2[3]
        else:
            seg_high2, seg_low2 = seg2[2], seg2[3]
        
        if seg3[4] == 'up':
            seg_low3, seg_high3 = seg3[2], seg3[3]
        else:
            seg_high3, seg_low3 = seg3[2], seg3[3]
        
        # 计算三个线段的重叠区间
        seg_zs_low = max(seg_low1, seg_low2, seg_low3)   # 线段中枢低点
        seg_zs_high = min(seg_high1, seg_high2, seg_high3)  # 线段中枢高点
        
        # 时间范围：从第一个线段起点到第三个线段终点
        seg_x_start = seg1[0]  # 第一个线段起点索引
        seg_x_end = seg3[1]    # 第三个线段终点索引
        
        # 判断是否有重叠且时间跨度足够
        if seg_zs_high > seg_zs_low and seg_x_end - seg_x_start > span:
            if seg_x_start > last_seg_zs_end:
                # 绘制线段中枢（紫色框）
                rect = patches.Rectangle(
                    (seg_x_start, seg_zs_low), seg_x_end - seg_x_start, seg_zs_high - seg_zs_low,
                    edgecolor='#ff00ff', facecolor='#ff00ff', alpha=0.2, linewidth=2,
                    zorder=0
                )
                ax.add_patch(rect)
                seg_zs_count += 1
                ax.text(seg_x_start + (seg_x_end-seg_x_start)/2, seg_zs_high, 
                        f'线段中枢{seg_zs_count}', ha='center', fontsize=9, 
                        color='white', zorder=5)
                
                last_seg_zs_end = seg_x_end
                j += step_formed
            else:
                j += step_none
        else:
            j += step_none


def draw_chart(ax, df, bi_points, segments, title_suffix, temp_bi=None):
    """
    绘制图表（笔+线段+中枢+临时笔）
    """
    # 绘制K线蜡烛图
    plot_candlestick(ax, df)
    
    # 绘制笔（蓝色线）- 连接相邻笔端点
    if DRAW_BI:
        for i in range(len(bi_points) - 1):
            x1, y1, t1 = bi_points[i]
            x2, y2, t2 = bi_points[i+1]
            ax.plot([x1, x2], [y1, y2], color='#0080ff', linewidth=2, zorder=3)
            ax.scatter(x1, y1, c='red' if t1=='top' else 'green', s=40, zorder=4, 
                       edgecolors='white', linewidths=0.5)
            ax.scatter(x2, y2, c='red' if t2=='top' else 'green', s=40, zorder=4,
                       edgecolors='white', linewidths=0.5)
        
        # 绘制临时笔（作为正常笔的一部分）- 最后一笔的未完成部分
        if temp_bi:
            x1, x2, y1, y2, bi_type = temp_bi
            # 临时笔使用与正常笔相同的样式（蓝色实线）
            ax.plot([x1, x2], [y1, y2], color='#0080ff', linewidth=2, zorder=3)
            # 根据笔类型设置端点颜色
            end_type = 'top' if bi_type == 'up' else 'bottom'
            ax.scatter(x2, y2, c='red' if end_type=='top' else 'green', s=40, zorder=4,
                       edgecolors='white', linewidths=0.5)
    
    # 绘制线段（黄色线）- 连接线段端点
    if DRAW_SEGMENT:
        for seg in segments:
            x1, x2, y1, y2, direction = seg
            ax.plot([x1, x2], [y1, y2], color='#ffff00', linewidth=3, zorder=5)
            ax.scatter(x1, y1, c='orange', s=80, zorder=6, edgecolors='white', linewidths=1)
            ax.scatter(x2, y2, c='orange', s=80, zorder=6, edgecolors='white', linewidths=1)
    
    # 绘制笔中枢（根据开关控制）
    if DRAW_BI_ZHONGSHU:
        draw_bi_zhongshu(ax, bi_points)
    
    # 绘制线段中枢（根据开关控制）
    if DRAW_SEGMENT_ZHONGSHU:
        draw_segment_zhongshu(ax, segments)
    
    # 设置标题和标签
    ax.set_title(f'缠论分析 - 600011 - {title_suffix}', fontsize=14, color='white')
    ax.set_xlabel('K线序号', fontsize=12, color='white')
    ax.set_ylabel('价格', fontsize=12, color='white')
    ax.tick_params(colors='white')
    ax.grid(True, alpha=0.2, color='gray')
    
    # 设置y轴范围
    price_range = df['high'].max() - df['low'].min()
    ax.set_ylim(df['low'].min() - price_range*0.05, df['high'].max() + price_range*0.05)


def analyze_and_plot(df, stock_code="600011"):
    """
    分析并绘图（使用DeepSeek方案）
    """
    # 1. 找笔的端点
    bi_points = find_bi_points(df)
    print(f"找到 {len(bi_points)} 个笔端点")
    
    # 打印前10个笔端点
    print("\n前10个笔端点:")
    for i, (idx, price, ptype) in enumerate(bi_points[:10]):
        print(f"  {i}: 索引={idx}, 价格={price:.2f}, 类型={ptype}")
    
    # 2. 找线段（基于特征序列分型的标准算法）
    segments = find_segments_by_feature_sequence(bi_points)
    print(f"\n找到 {len(segments)} 条线段（特征序列分型）")
    
    # 打印线段详情
    if segments:
        print("\n线段详情:")
        for i, (x1, x2, y1, y2, direction) in enumerate(segments):
            print(f"  线段{i+1}: 从({x1}, {y1:.2f})到({x2}, {y2:.2f}), 方向={direction}")
    else:
        print("\n警告: 未找到任何线段！")
    
    # 3. 查找临时笔
    temp_bi = find_temporary_bi(bi_points, df)
    if temp_bi:
        print(f"\n找到临时笔: 从索引{temp_bi[0]}到{temp_bi[1]}, 类型={temp_bi[4]}")
    else:
        print("\n未找到临时笔")
    
    # 4. 绘图
    fig, ax = plt.subplots(figsize=(16, 10), facecolor='black')
    ax.set_facecolor('black')
    
    draw_chart(ax, df, bi_points, segments, '蓝线:笔(含临时笔) | 黄线:线段 | 橙框:笔中枢 | 紫框:线段中枢', temp_bi)
    
    plt.tight_layout()
    
    # 保存图表到文件
    output_path = os.path.join(os.path.dirname(__file__), 'chanlun5_1_output.png')
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='black')
    print(f"\n图表已保存到: {output_path}")
    
    plt.show()
    
    return bi_points, segments


# 运行
if __name__ == "__main__":
    print("="*60)
    print("缠论分析 - 基于特征序列分型的线段识别")
    print("="*60)
    print("\n线段识别规则:")
    print("  1. 线段至少由3笔构成")
    print("  2. 上涨线段：特征序列取奇数笔的顶，形成顶分型时结束")
    print("  3. 下跌线段：特征序列取奇数笔的底，形成底分型时结束")
    print("  4. 处理特征序列的包含关系")
    print("="*60)
    
    try:
        df = load_stock_data_from_csv("600011_daily.csv")
        bi, seg = analyze_and_plot(df)
        
        print(f"\n结果:")
        print(f"  笔端点: {len(bi)} 个")
        print(f"  线段: {len(seg)} 条")
        
    except FileNotFoundError as e:
        print(f"\n错误: {e}")
        print("\n解决方法:")
        print("1. 确保 600011_daily.csv 文件存在于当前目录")
    except Exception as e:
        print(f"\n错误: {e}")
