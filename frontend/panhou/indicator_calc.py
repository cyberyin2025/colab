"""
指标计算模块（进阶优化版 - 四层架构）
===========================================================================
【架构优化说明】
---------------------------------------------------------------------------
本次优化在原有三层架构基础上，新增了【IO层面的批量预加载优化】：

一、优化历史
---------------------------------------------------------------------------
【第一阶段】批量入库优化（已完成）
  - 每100只股票批量保存一次
  - 减少数据库写入次数

【第二阶段】算法共享优化（已完成）
  - 数据预处理层：一次性获取配置+计算共享MA/STD/EMA
  - 优化后的指标计算层：从预处理层获取共享数据
  - 预计提升：30-50%

【第三阶段】IO批量预加载优化（本次新增）⭐⭐⭐
  - 新增：kline_loader.py - 批量K线加载器
  - 一次性查询所有股票K线（5000次→1次SQL查询）
  - 代码格式自动转换（sh600000 ↔ 600000）
  - 支持分批加载（防止内存溢出）
  - 预计提升：IO时间减少80-90%，总体速度提升50-70%

【第四阶段】多进程并行计算（预留接口）⭐⭐
  - 新增：parallel_processor.py - 多进程处理器
  - 使用多进程并行计算（留1个核心给系统）
  - 当前在Streamlit环境下暂不启用（Streamlit对多进程支持有限）
  - 预留接口，后续可在独立脚本中使用
  - 预计提升：在第三阶段基础上再提升3-5倍

【第五阶段】Numba JIT加速（预留，待后续优化）
  - 预留接口在 parallel_processor.py
  - 使用Numba加速计算密集型循环
  - 预计提升：在第四阶段基础上再提升20-50%
  - 当前暂不实施，有机会再改进

二、四层架构详解
---------------------------------------------------------------------------
第一层：数据批量加载层（新增）
  文件：src/common/zhibiao/kline_loader.py
  功能：
    - 一次性批量加载所有股票的K线数据
    - 避免逐只股票查询数据库
    - 支持代码格式转换
    - 支持分批加载

第二层：数据预处理层（已有）
  文件：src/common/zhibiao/data_preprocessor.py
  功能：
    - 一次性获取所有配置参数
    - 预先计算共享MA/STD/EMA

第三层：优化后的指标计算层（已有）
  文件：src/common/zhibiao/optimized_calculators.py
  功能：
    - 从预处理层获取共享数据
    - 只计算指标特有的逻辑

第四层：批量保存层（已有）
  文件：src/frontend/panhou/indicator_calc.py
  功能：
    - 批量入库（每100只保存一次）
    - 停止计算功能
    - 进度更新

三、文件清单
---------------------------------------------------------------------------
【新建文件】
  docs/指标优化进阶方案.md          - 优化方案详细文档
  src/common/zhibiao/kline_loader.py  - 批量K线加载器
  src/common/zhibiao/parallel_processor.py - 多进程处理器（预留）

【修改文件】
  src/frontend/panhou/indicator_calc.py - 集成批量加载功能

【已有文件】
  src/common/zhibiao/data_preprocessor.py
  src/common/zhibiao/optimized_calculators.py

四、预期性能提升（预估）
---------------------------------------------------------------------------
| 场景 | 5000只股票耗时 | 提升倍数 |
|------|----------------|----------|
| 原有方案（逐只查询+单进程） | ~30分钟 | 1x |
| +算法共享优化（第二阶段） | ~20分钟 | 1.5x |
| +IO批量预加载（第三阶段） | ~8分钟 | 3.75x |
| +多进程并行（第四阶段，预留） | ~2分钟 | 15x |
| +Numba加速（第五阶段，预留） | ~1分钟 | 30x |

===========================================================================
"""
import streamlit as st
import pandas as pd
import sys
import os
import duckdb
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(os.path.dirname(current_dir))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from shared.tdxdata.db_config import get_db_path
from shared.tdxdata.blk.getblk_stock import read_blocknew_cfg, read_blk_file
from .indicator_persistence import IndicatorPersistence
from indicator.zb.zb_mat_cal import MATCalculator
from indicator.zb.zb_volpos_cal import VOLPOSCalculator
from indicator.zb.zb_gblw_cal import GBLWCalculator
from indicator.zb.zb_myvol_cal import MYVOLCalculator
from indicator.zb.zb_mymacd_cal import MyMACDCalculator

# ==============================================
# 全局配置：可在此处调整参数
# ==============================================
BATCH_SIZE = 100  # 每处理多少只股票后批量保存一次
PROGRESS_UPDATE_INTERVAL = 10  # 每多少只股票更新一次进度显示


def get_latest_trade_date():
    """获取最新交易日"""
    db_path = get_db_path()
    with duckdb.connect(db_path) as conn:
        try:
            df = conn.execute("""
                SELECT MAX(trade_date) as max_date 
                FROM kline_daily
            """).df()
            if len(df) > 0 and pd.notna(df.iloc[0]['max_date']):
                return df.iloc[0]['max_date']
            return None
        except Exception as e:
            print(f"获取最新交易日失败: {e}")
            return None


def get_stock_kline_data(stock_code, trade_date, db_path, days=100):
    """获取股票K线数据"""
    with duckdb.connect(db_path) as conn:
        try:
            if stock_code.startswith('6'):
                full_code = 'sh' + stock_code
            elif stock_code.startswith('0') or stock_code.startswith('3'):
                full_code = 'sz' + stock_code
            elif stock_code.startswith('9'):
                full_code = 'bj' + stock_code
            else:
                return pd.DataFrame()
            
            df = conn.execute("""
                SELECT 
                    trade_date as datetime,
                    open as open_price,
                    high as high_price,
                    low as low_price,
                    close as close_price,
                    volume
                FROM kline_daily
                WHERE code = ? AND trade_date <= ?
                ORDER BY trade_date ASC
                LIMIT ?
            """, [full_code, trade_date, days]).df()
            return df
        except Exception as e:
            print(f"获取K线数据失败: {e}")
            return pd.DataFrame()


def get_all_stocks(db_path):
    """获取所有股票列表"""
    with duckdb.connect(db_path) as conn:
        try:
            df = conn.execute("""
                SELECT code, name 
                FROM stocklist
                ORDER BY code
            """).df()
            return df
        except Exception as e:
            print(f"获取股票列表失败: {e}")
            return pd.DataFrame()


def get_concept_stocks():
    """从概念指数股票池读取股票"""
    concept_stock_path = os.path.join(current_dir, "workfile", "concept_stock_list.csv")
    if os.path.exists(concept_stock_path):
        try:
            df = pd.read_csv(concept_stock_path, encoding='utf-8-sig', dtype={'代码': str})
            return df
        except Exception as e:
            print(f"加载概念股票池失败: {e}")
    return pd.DataFrame()


def calculate_and_save_indicators(stocks, trade_date, use_mat, use_gblw, use_volpos, use_volume, use_macd, period=5, progress_callback=None, stop_flag=None):
    """
    计算并保存指标（优化版：批量入库）
    
    参数:
        stocks: 股票池 DataFrame
        trade_date: 交易日期
        use_mat/use_gblw/...: 是否计算各指标
        period: 周期
        progress_callback: 进度回调函数
        stop_flag: 停止标志（通过 st.session_state 传入）
    """
    db_path = get_db_path()
    persistence = IndicatorPersistence()
    
    mat_calc = MATCalculator() if use_mat else None
    volpos_calc = VOLPOSCalculator() if use_volpos else None
    gblw_calc = GBLWCalculator() if use_gblw else None
    myvol_calc = MYVOLCalculator() if use_volume else None
    mymacd_calc = MyMACDCalculator() if use_macd else None
    
    results_display = []
    total = len(stocks)
    
    batch_mat_data = []
    batch_volpos_data = []
    batch_gblw_data = []
    batch_myvol_data = []
    batch_mymacd_data = []
    
    conn = duckdb.connect(db_path)
    stopped = False
    
    try:
        for idx, (_, stock) in enumerate(stocks.iterrows(), 1):
            if stop_flag and st.session_state.get(stop_flag, False):
                print("计算已停止，不保存当前批次")
                stopped = True
                break
            
            stock_code = stock['code']
            stock_name = stock['name']
            
            df_kline = get_stock_kline_data(stock_code, trade_date, db_path, days=150)
            
            if len(df_kline) < 60:
                continue
            
            result_display = {
                '代码': stock_code,
                '名称': stock_name
            }
            
            if use_mat and mat_calc:
                try:
                    df_mat = mat_calc.calculate(df_kline, stock_code, period=period)
                    if len(df_mat) > 0:
                        last_row = df_mat.iloc[-1]
                        batch_mat_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'mat4': last_row.get('mat4'),
                            'ma2': last_row.get('ma2'),
                            'ma3': last_row.get('ma3'),
                            'ma4': last_row.get('ma4'),
                            'ma5': last_row.get('ma5'),
                            'ma6': last_row.get('ma6'),
                            'ma7': last_row.get('ma7'),
                            'ma8': last_row.get('ma8'),
                            'fcma2': last_row.get('fcma2'),
                            'fcma3': last_row.get('fcma3'),
                            'fcma4': last_row.get('fcma4'),
                            'fcma5': last_row.get('fcma5'),
                            'fcma6': last_row.get('fcma6'),
                            'fcma7': last_row.get('fcma7'),
                            'fcma8': last_row.get('fcma8'),
                            'sumvalid': last_row.get('sumvalid')
                        })
                        result_display['MAT_sumvalid'] = last_row.get('sumvalid')
                except Exception as e:
                    print(f"计算MAT指标失败 {stock_code}: {e}")
            
            if use_volpos and volpos_calc:
                try:
                    df_volpos = volpos_calc.calculate(df_kline, stock_code, period=period)
                    if len(df_volpos) > 0:
                        last_row = df_volpos.iloc[-1]
                        batch_volpos_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'hi': last_row.get('hi'),
                            'lo': last_row.get('lo'),
                            'bvlevel': last_row.get('bvlevel'),
                            'bvsumrate': last_row.get('bvsumrate')
                        })
                        result_display['volPOS_bvsumrate'] = round(last_row.get('bvsumrate', 0), 2)
                except Exception as e:
                    print(f"计算volPOS指标失败 {stock_code}: {e}")
            
            if use_gblw and gblw_calc:
                try:
                    df_gblw = gblw_calc.calculate(df_kline, stock_code, period=period)
                    if len(df_gblw) > 0:
                        last_row = df_gblw.iloc[-1]
                        batch_gblw_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'MAFC2': last_row.get('MAFC2'),
                            'MAFC3': last_row.get('MAFC3'),
                            'MAFC4': last_row.get('MAFC4'),
                            'MAFC5': last_row.get('MAFC5'),
                            'MAFC6': last_row.get('MAFC6'),
                            'MAFC7': last_row.get('MAFC7'),
                            'MAFC8': last_row.get('MAFC8'),
                            'SUMFC': last_row.get('SUMFC'),
                            'SUMFCGROW': last_row.get('SUMFCGROW'),
                            'SUMDIR': last_row.get('SUMDIR'),
                            'SUMTYPE': last_row.get('SUMTYPE'),
                            'SUMBENCH1': last_row.get('SUMBENCH1'),
                            'SUMBENCH2': last_row.get('SUMBENCH2'),
                            'SUMBENCH3': last_row.get('SUMBENCH3'),
                            'SUMBENCH4': last_row.get('SUMBENCH4')
                        })
                        result_display['GBLW_sumFC'] = round(last_row.get('SUMFC', 0), 2)
                        result_display['GBLW_sumType'] = last_row.get('SUMTYPE')
                except Exception as e:
                    print(f"计算GBLW指标失败 {stock_code}: {e}")
            
            if use_volume and myvol_calc:
                try:
                    df_myvol = myvol_calc.calculate(df_kline, stock_code, period=period)
                    if len(df_myvol) > 0:
                        last_row = df_myvol.iloc[-1]
                        batch_myvol_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'vvol': last_row.get('vvol'),
                            'vol5': last_row.get('vol5'),
                            'vol60': last_row.get('vol60')
                        })
                        result_display['vol5'] = round(last_row.get('vol5', 0), 2)
                        result_display['vol60'] = round(last_row.get('vol60', 0), 2)
                except Exception as e:
                    print(f"计算MYVOL指标失败 {stock_code}: {e}")
            
            if use_macd and mymacd_calc:
                try:
                    df_mymacd = mymacd_calc.calculate(df_kline, stock_code, period=period)
                    if len(df_mymacd) > 0:
                        last_row = df_mymacd.iloc[-1]
                        batch_mymacd_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'dif': last_row.get('dif'),
                            'dea': last_row.get('dea'),
                            'macd': last_row.get('macd_bar'),
                            'signal': last_row.get('signal')
                        })
                        result_display['DIF'] = round(last_row.get('dif', 0), 4)
                        result_display['DEA'] = round(last_row.get('dea', 0), 4)
                        result_display['MACD'] = round(last_row.get('macd_bar', 0), 4)
                except Exception as e:
                    print(f"计算MYMACD指标失败 {stock_code}: {e}")
            
            results_display.append(result_display)
            
            if idx % BATCH_SIZE == 0:
                if not stopped:
                    if len(batch_mat_data) > 0:
                        persistence.save_mat_indicators_batch(pd.DataFrame(batch_mat_data), conn)
                        batch_mat_data = []
                    if len(batch_volpos_data) > 0:
                        persistence.save_volpos_indicators_batch(pd.DataFrame(batch_volpos_data), conn)
                        batch_volpos_data = []
                    if len(batch_gblw_data) > 0:
                        persistence.save_gblw_indicators_batch(pd.DataFrame(batch_gblw_data), conn)
                        batch_gblw_data = []
                    if len(batch_myvol_data) > 0:
                        persistence.save_myvol_indicators_batch(pd.DataFrame(batch_myvol_data), conn)
                        batch_myvol_data = []
                    if len(batch_mymacd_data) > 0:
                        persistence.save_mymacd_indicators_batch(pd.DataFrame(batch_mymacd_data), conn)
                        batch_mymacd_data = []
                    print(f"已批量保存 {idx} 只股票的指标")
            
            if progress_callback and idx % PROGRESS_UPDATE_INTERVAL == 0:
                progress_callback(idx, total)
        
        if not stopped:
            if len(batch_mat_data) > 0:
                persistence.save_mat_indicators_batch(pd.DataFrame(batch_mat_data), conn)
            if len(batch_volpos_data) > 0:
                persistence.save_volpos_indicators_batch(pd.DataFrame(batch_volpos_data), conn)
            if len(batch_gblw_data) > 0:
                persistence.save_gblw_indicators_batch(pd.DataFrame(batch_gblw_data), conn)
            if len(batch_myvol_data) > 0:
                persistence.save_myvol_indicators_batch(pd.DataFrame(batch_myvol_data), conn)
            if len(batch_mymacd_data) > 0:
                persistence.save_mymacd_indicators_batch(pd.DataFrame(batch_mymacd_data), conn)
            
            if progress_callback:
                progress_callback(total, total)
    
    finally:
        conn.close()
    
    return pd.DataFrame(results_display)


def calculate_and_save_indicators_optimized_v2(stocks, trade_date, use_mat, use_gblw, use_volpos, use_volume, use_macd, period=5, progress_callback=None, stop_flag=None):
    """
    计算并保存指标（进阶优化版：IO批量预加载 + 算法共享）
    
    优化内容：
      1. IO批量预加载：一次性查询所有股票K线（5000次→1次SQL）
      2. 算法共享优化：DataPreprocessor预先计算共享MA/STD/EMA
      3. 批量保存：每100只保存一次
    
    参数:
        stocks: 股票池 DataFrame
        trade_date: 交易日期
        use_mat/use_gblw/...: 是否计算各指标
        period: 周期
        progress_callback: 进度回调函数
        stop_flag: 停止标志（通过 st.session_state 传入）
    """
    db_path = get_db_path()
    persistence = IndicatorPersistence()
    
    from indicator.zb.data_preprocessor import DataPreprocessor
    from indicator.zb.optimized_calculators import OptimizedMATCalculator, OptimizedGBLWCalculator, OptimizedMYVOLCalculator, OptimizedMACDCalculator
    from indicator.zb.zb_volpos_cal import VOLPOSCalculator
    from indicator.zb.kline_loader import BatchKlineLoader
    
    mat_calc = OptimizedMATCalculator() if use_mat else None
    volpos_calc = VOLPOSCalculator() if use_volpos else None
    gblw_calc = OptimizedGBLWCalculator() if use_gblw else None
    myvol_calc = OptimizedMYVOLCalculator() if use_volume else None
    mymacd_calc = OptimizedMACDCalculator() if use_macd else None
    
    results_display = []
    total = len(stocks)
    
    batch_mat_data = []
    batch_volpos_data = []
    batch_gblw_data = []
    batch_myvol_data = []
    batch_mymacd_data = []
    
    conn = duckdb.connect(db_path)
    stopped = False
    
    try:
        with st.spinner("正在批量预加载K线数据..."):
            loader = BatchKlineLoader()
            stock_codes = stocks['code'].tolist()
            kline_dict = loader.preload_all_kline(
                stock_codes,
                trade_date,
                db_path,
                days=150,
                min_data_days=60
            )
            st.info(f"✅ 已预加载 {len(kline_dict)} 只股票的K线数据")
        
        for idx, (_, stock) in enumerate(stocks.iterrows(), 1):
            if stop_flag and st.session_state.get(stop_flag, False):
                print("计算已停止，不保存当前批次")
                stopped = True
                break
            
            stock_code = stock['code']
            stock_name = stock['name']
            
            df_kline = kline_dict.get(stock_code)
            if df_kline is None or len(df_kline) < 60:
                continue
            
            result_display = {
                '代码': stock_code,
                '名称': stock_name
            }
            
            preprocessor = None
            if use_mat or use_gblw or use_volume or use_macd:
                preprocessor = DataPreprocessor(df_kline, period=period)
            
            if use_mat and mat_calc and preprocessor:
                try:
                    df_mat = mat_calc.calculate(preprocessor, show_ma=2)
                    if len(df_mat) > 0:
                        last_row = df_mat.iloc[-1]
                        batch_mat_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'mat4': last_row.get('mat4'),
                            'ma2': last_row.get('ma2'),
                            'ma3': last_row.get('ma3'),
                            'ma4': last_row.get('ma4'),
                            'ma5': last_row.get('ma5'),
                            'ma6': last_row.get('ma6'),
                            'ma7': last_row.get('ma7'),
                            'ma8': last_row.get('ma8'),
                            'fcma2': last_row.get('fcma2'),
                            'fcma3': last_row.get('fcma3'),
                            'fcma4': last_row.get('fcma4'),
                            'fcma5': last_row.get('fcma5'),
                            'fcma6': last_row.get('fcma6'),
                            'fcma7': last_row.get('fcma7'),
                            'fcma8': last_row.get('fcma8'),
                            'sumvalid': last_row.get('sumvalid')
                        })
                        result_display['MAT_sumvalid'] = last_row.get('sumvalid')
                except Exception as e:
                    print(f"计算MAT指标失败 {stock_code}: {e}")
            
            if use_volpos and volpos_calc:
                try:
                    df_volpos = volpos_calc.calculate(df_kline, stock_code, period=period)
                    if len(df_volpos) > 0:
                        last_row = df_volpos.iloc[-1]
                        batch_volpos_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'hi': last_row.get('hi'),
                            'lo': last_row.get('lo'),
                            'bvlevel': last_row.get('bvlevel'),
                            'bvsumrate': last_row.get('bvsumrate')
                        })
                        result_display['volPOS_bvsumrate'] = round(last_row.get('bvsumrate', 0), 2)
                except Exception as e:
                    print(f"计算volPOS指标失败 {stock_code}: {e}")
            
            if use_gblw and gblw_calc and preprocessor:
                try:
                    df_gblw = gblw_calc.calculate(preprocessor)
                    if len(df_gblw) > 0:
                        last_row = df_gblw.iloc[-1]
                        batch_gblw_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'MAFC2': last_row.get('MAFC2'),
                            'MAFC3': last_row.get('MAFC3'),
                            'MAFC4': last_row.get('MAFC4'),
                            'MAFC5': last_row.get('MAFC5'),
                            'MAFC6': last_row.get('MAFC6'),
                            'MAFC7': last_row.get('MAFC7'),
                            'MAFC8': last_row.get('MAFC8'),
                            'SUMFC': last_row.get('SUMFC'),
                            'SUMFCGROW': last_row.get('SUMFCGROW'),
                            'SUMDIR': last_row.get('SUMDIR'),
                            'SUMTYPE': last_row.get('SUMTYPE'),
                            'SUMBENCH1': last_row.get('SUMBENCH1'),
                            'SUMBENCH2': last_row.get('SUMBENCH2'),
                            'SUMBENCH3': last_row.get('SUMBENCH3'),
                            'SUMBENCH4': last_row.get('SUMBENCH4')
                        })
                        result_display['GBLW_sumFC'] = round(last_row.get('SUMFC', 0), 2)
                        result_display['GBLW_sumType'] = last_row.get('SUMTYPE')
                except Exception as e:
                    print(f"计算GBLW指标失败 {stock_code}: {e}")
            
            if use_volume and myvol_calc and preprocessor:
                try:
                    df_myvol = myvol_calc.calculate(preprocessor)
                    if len(df_myvol) > 0:
                        last_row = df_myvol.iloc[-1]
                        batch_myvol_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'vvol': last_row.get('vvol'),
                            'vol5': last_row.get('vol5'),
                            'vol60': last_row.get('vol60')
                        })
                        result_display['vol5'] = round(last_row.get('vol5', 0), 2)
                        result_display['vol60'] = round(last_row.get('vol60', 0), 2)
                except Exception as e:
                    print(f"计算MYVOL指标失败 {stock_code}: {e}")
            
            if use_macd and mymacd_calc and preprocessor:
                try:
                    df_mymacd = mymacd_calc.calculate(preprocessor)
                    if len(df_mymacd) > 0:
                        last_row = df_mymacd.iloc[-1]
                        batch_mymacd_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'dif': last_row.get('dif'),
                            'dea': last_row.get('dea'),
                            'macd': last_row.get('macd_bar'),
                            'signal': last_row.get('signal')
                        })
                        result_display['DIF'] = round(last_row.get('dif', 0), 4)
                        result_display['DEA'] = round(last_row.get('dea', 0), 4)
                        result_display['MACD'] = round(last_row.get('macd_bar', 0), 4)
                except Exception as e:
                    print(f"计算MYMACD指标失败 {stock_code}: {e}")
            
            results_display.append(result_display)
            
            if idx % BATCH_SIZE == 0:
                if not stopped:
                    if len(batch_mat_data) > 0:
                        persistence.save_mat_indicators_batch(pd.DataFrame(batch_mat_data), conn)
                        batch_mat_data = []
                    if len(batch_volpos_data) > 0:
                        persistence.save_volpos_indicators_batch(pd.DataFrame(batch_volpos_data), conn)
                        batch_volpos_data = []
                    if len(batch_gblw_data) > 0:
                        persistence.save_gblw_indicators_batch(pd.DataFrame(batch_gblw_data), conn)
                        batch_gblw_data = []
                    if len(batch_myvol_data) > 0:
                        persistence.save_myvol_indicators_batch(pd.DataFrame(batch_myvol_data), conn)
                        batch_myvol_data = []
                    if len(batch_mymacd_data) > 0:
                        persistence.save_mymacd_indicators_batch(pd.DataFrame(batch_mymacd_data), conn)
                        batch_mymacd_data = []
                    print(f"已批量保存 {idx} 只股票的指标")
            
            if progress_callback and idx % PROGRESS_UPDATE_INTERVAL == 0:
                progress_callback(idx, total)
        
        if not stopped:
            if len(batch_mat_data) > 0:
                persistence.save_mat_indicators_batch(pd.DataFrame(batch_mat_data), conn)
            if len(batch_volpos_data) > 0:
                persistence.save_volpos_indicators_batch(pd.DataFrame(batch_volpos_data), conn)
            if len(batch_gblw_data) > 0:
                persistence.save_gblw_indicators_batch(pd.DataFrame(batch_gblw_data), conn)
            if len(batch_myvol_data) > 0:
                persistence.save_myvol_indicators_batch(pd.DataFrame(batch_myvol_data), conn)
            if len(batch_mymacd_data) > 0:
                persistence.save_mymacd_indicators_batch(pd.DataFrame(batch_mymacd_data), conn)
            
            if progress_callback:
                progress_callback(total, total)
    
    finally:
        conn.close()
    
    return pd.DataFrame(results_display)


def show_indicator_calc():
    st.markdown("""
        <style>
            h1 {font-size: 1.5rem !important;}
            h2 {font-size: 1.2rem !important;}
            h3 {font-size: 1rem !important;}
            .stMarkdown h3 {font-size: 1rem !important;}
            .small-label {font-size: 0.875rem !important;}
            .main {padding-top: 0rem !important;}
            .block-container {padding-top: 1rem !important;}
        </style>
    """, unsafe_allow_html=True)
    
    st.header("📊 盘后分析 - 指标计算")
    
    db_path = get_db_path()
    
    latest_trade_date = get_latest_trade_date()
    if not latest_trade_date:
        latest_trade_date = datetime.now().date()
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 📋 股票池筛选区")
        
        use_concept_pool = st.checkbox("使用概念指数股票池", value=False)
        if use_concept_pool:
            concept_stock_path = os.path.join(current_dir, "workfile", "concept_stock_list.csv")
            if os.path.exists(concept_stock_path):
                st.success("✅ 找到概念指数股票池文件")
            else:
                st.warning("⚠️ 未找到概念指数股票池文件")
        
        use_tdx_blocks = st.checkbox("使用通达信自定义板块", value=False)
        selected_blocks = []
        if use_tdx_blocks:
            try:
                blocks = read_blocknew_cfg()
                
                st.markdown("#### 选择通达信板块")
                block_search = st.text_input("搜索板块", placeholder="输入板块名称搜索...", key="indicator_block_search")
                
                filtered_blocks = blocks
                if block_search:
                    filtered_blocks = [b for b in blocks if block_search.lower() in b['name'].lower()]
                
                st.markdown(f"找到 {len(filtered_blocks)} 个板块")
                
                if len(filtered_blocks) > 0:
                    page_size = 20
                    total_pages = (len(filtered_blocks) + page_size - 1) // page_size
                    
                    if total_pages > 1:
                        page = st.number_input("页码", min_value=1, max_value=total_pages, value=1, step=1, key="indicator_block_page")
                    else:
                        page = 1
                    
                    start_idx = (page - 1) * page_size
                    end_idx = min(start_idx + page_size, len(filtered_blocks))
                    page_blocks = filtered_blocks[start_idx:end_idx]
                    
                    st.markdown(f"显示第 {page}/{total_pages} 页 ({start_idx+1}-{end_idx})")
                    
                    for block in page_blocks:
                        if st.checkbox(f"📁 {block['name']}", key=f"indicator_block_{block['name']}"):
                            selected_blocks.append(block)
                
                if len(selected_blocks) > 0:
                    st.info(f"已选择 {len(selected_blocks)} 个板块")
            except Exception as e:
                st.error(f"读取通达信板块失败: {e}")
        
        use_full_market = st.checkbox("使用全市场股票池", value=True)
        
        st.divider()
        
        st.markdown("### 🔧 计算配置")
        
        calc_mode = st.radio(
            "计算模式",
            ["当日指标计算", "历史指标计算"],
            index=0,
            key="calc_mode"
        )
        
        if calc_mode == "当日指标计算":
            selected_date = st.date_input(
                "选择日期",
                value=latest_trade_date,
                key="single_calc_date"
            )
        else:
            col_date1, col_date2 = st.columns(2)
            with col_date1:
                start_date = st.date_input(
                    "开始日期",
                    value=latest_trade_date,
                    key="start_calc_date"
                )
            with col_date2:
                end_date = st.date_input(
                    "结束日期",
                    value=latest_trade_date,
                    key="end_calc_date"
                )
        
        st.divider()
        
        st.markdown("#### ⚡ 优化模式")
        optimization_mode = st.radio(
            "选择优化模式",
            ["原有模式（逐只查询）", "算法共享优化（三层架构）", "进阶优化（IO批量预加载）⭐"],
            index=2,
            key="optimization_mode",
            help="推荐使用「进阶优化」模式，预计速度提升3-4倍！\n\n- 原有模式：逐只查询数据库（最慢）\n- 算法共享优化：共享MA/STD/EMA计算（中速）\n- 进阶优化：批量预加载K线 + 算法共享（最快）"
        )
        
        st.divider()
        
        st.markdown("#### 选择指标")
        
        use_mat = st.checkbox("MAT 指标", value=True, key="use_mat")
        use_gblw = st.checkbox("GBLW 指标", value=True, key="use_gblw")
        use_volpos = st.checkbox("volPOS 指标", value=True, key="use_volpos")
        use_volume = st.checkbox("成交量指标", value=True, key="use_volume")
        use_macd = st.checkbox("MACD 指标", value=True, key="use_macd")
        
        st.divider()
        
        col_btn_start, col_btn_stop = st.columns(2)
        
        with col_btn_start:
            if st.button("📊 开始计算", type="primary", key="start_calc_btn"):
                st.session_state['stop_calc'] = False
                
                with st.spinner("正在收集股票池..."):
                    stock_pool = pd.DataFrame()
                    
                    if use_concept_pool:
                        concept_stocks = get_concept_stocks()
                        if len(concept_stocks) > 0:
                            if '股票代码' in concept_stocks.columns:
                                concept_stocks = concept_stocks.rename(columns={'股票代码': 'code', '股票名称': 'name'})
                            elif '代码' in concept_stocks.columns:
                                concept_stocks = concept_stocks.rename(columns={'代码': 'code', '名称': 'name'})
                            stock_pool = pd.concat([stock_pool, concept_stocks], ignore_index=True)
                    
                    if use_tdx_blocks and len(selected_blocks) > 0:
                        for block in selected_blocks:
                            try:
                                block_stocks = read_blk_file(block['pinyin'])
                                if block_stocks:
                                    df_block = pd.DataFrame({'code': block_stocks})
                                    stock_pool = pd.concat([stock_pool, df_block], ignore_index=True)
                            except Exception as e:
                                print(f"读取板块 {block['name']} 失败: {e}")
                    
                    if use_full_market or len(stock_pool) == 0:
                        all_stocks = get_all_stocks(db_path)
                        if len(all_stocks) > 0:
                            stock_pool = pd.concat([stock_pool, all_stocks], ignore_index=True)
                    
                    if len(stock_pool) > 0:
                        if 'code' in stock_pool.columns:
                            stock_pool = stock_pool.drop_duplicates(subset=['code'])
                        else:
                            stock_pool = stock_pool.drop_duplicates()
                    
                    if len(stock_pool) == 0:
                        st.warning("未获取到股票池数据")
                    else:
                        calc_date = selected_date if calc_mode == "当日指标计算" else end_date
                        
                        mode_text = {
                            "原有模式（逐只查询）": "原有模式",
                            "算法共享优化（三层架构）": "算法共享优化",
                            "进阶优化（IO批量预加载）⭐": "进阶优化（IO批量预加载）"
                        }
                        
                        st.info(f"📊 开始计算 {len(stock_pool)} 只股票的指标 ({mode_text[optimization_mode]}，每{BATCH_SIZE}只批量保存)...")
                        
                        progress_bar = st.progress(0)
                        status_text = st.empty()
                        
                        def update_progress(current, total):
                            progress = current / total
                            progress_bar.progress(progress)
                            status_text.text(f"已计算 {current}/{total} 只股票 ({int(progress*100)}%)")
                        
                        if optimization_mode == "原有模式（逐只查询）":
                            df_result = calculate_and_save_indicators(
                                stock_pool,
                                calc_date,
                                use_mat,
                                use_gblw,
                                use_volpos,
                                use_volume,
                                use_macd,
                                progress_callback=update_progress,
                                stop_flag='stop_calc'
                            )
                        elif optimization_mode == "算法共享优化（三层架构）":
                            df_result = calculate_and_save_indicators_optimized(
                                stock_pool,
                                calc_date,
                                use_mat,
                                use_gblw,
                                use_volpos,
                                use_volume,
                                use_macd,
                                progress_callback=update_progress,
                                stop_flag='stop_calc'
                            )
                        else:
                            df_result = calculate_and_save_indicators_optimized_v2(
                                stock_pool,
                                calc_date,
                                use_mat,
                                use_gblw,
                                use_volpos,
                                use_volume,
                                use_macd,
                                progress_callback=update_progress,
                                stop_flag='stop_calc'
                            )
                        
                        df_result['代码'] = df_result['代码'].astype(str)
                        st.session_state['calc_result'] = df_result
                        st.session_state['calc_started'] = True
                        
                        if st.session_state.get('stop_calc', False):
                            st.warning(f"⏹️ 计算已停止，已完成 {len(df_result)} 只股票")
                        else:
                            st.success(f"✅ 指标计算完成，共计算 {len(df_result)} 只股票")
        
        with col_btn_stop:
            if st.button("⏹️ 停止计算", type="secondary", key="stop_calc_btn"):
                st.session_state['stop_calc'] = True
                st.warning("已发送停止信号，将立即停止...")
    
    with col2:
        st.markdown("### 📊 指标结果")
        
        if 'calc_started' in st.session_state and st.session_state['calc_started'] and 'calc_result' in st.session_state:
            df = st.session_state['calc_result']
            df['代码'] = df['代码'].astype(str)
            
            df_page = df.head(10)
            
            st.dataframe(df_page, use_container_width=True, hide_index=True)
            
            if len(df) > 10:
                st.info(f"显示前 10 条，共 {len(df)} 条结果")
        else:
            st.info("💡 选择股票池和指标后点击「开始计算」")


# ==============================================
# 优化架构计算函数（新增）
# ==============================================

def calculate_and_save_indicators_optimized(stocks, trade_date, use_mat, use_gblw, use_volpos, use_volume, use_macd, period=5, progress_callback=None, stop_flag=None):
    """
    计算并保存指标（优化版：三层架构）
    
    优化内容：
      1. 数据预处理层：一次性获取配置+计算共享MA/STD/EMA
      2. 各指标从预处理层获取共享数据
      3. 批量保存（保持原有优化）
    
    参数:
        stocks: 股票池 DataFrame
        trade_date: 交易日期
        use_mat/use_gblw/...: 是否计算各指标
        period: 周期
        progress_callback: 进度回调函数
        stop_flag: 停止标志（通过 st.session_state 传入）
    """
    db_path = get_db_path()
    persistence = IndicatorPersistence()
    
    from indicator.zb.data_preprocessor import DataPreprocessor
    from indicator.zb.optimized_calculators import OptimizedMATCalculator, OptimizedGBLWCalculator, OptimizedMYVOLCalculator, OptimizedMACDCalculator
    from indicator.zb.zb_volpos_cal import VOLPOSCalculator
    
    mat_calc = OptimizedMATCalculator() if use_mat else None
    volpos_calc = VOLPOSCalculator() if use_volpos else None
    gblw_calc = OptimizedGBLWCalculator() if use_gblw else None
    myvol_calc = OptimizedMYVOLCalculator() if use_volume else None
    mymacd_calc = OptimizedMACDCalculator() if use_macd else None
    
    results_display = []
    total = len(stocks)
    
    batch_mat_data = []
    batch_volpos_data = []
    batch_gblw_data = []
    batch_myvol_data = []
    batch_mymacd_data = []
    
    conn = duckdb.connect(db_path)
    stopped = False
    
    try:
        for idx, (_, stock) in enumerate(stocks.iterrows(), 1):
            if stop_flag and st.session_state.get(stop_flag, False):
                print("计算已停止，不保存当前批次")
                stopped = True
                break
            
            stock_code = stock['code']
            stock_name = stock['name']
            
            df_kline = get_stock_kline_data(stock_code, trade_date, db_path, days=150)
            
            if len(df_kline) < 60:
                continue
            
            result_display = {
                '代码': stock_code,
                '名称': stock_name
            }
            
            preprocessor = None
            if use_mat or use_gblw or use_volume or use_macd:
                preprocessor = DataPreprocessor(df_kline, period=period)
            
            if use_mat and mat_calc and preprocessor:
                try:
                    df_mat = mat_calc.calculate(preprocessor, show_ma=2)
                    if len(df_mat) > 0:
                        last_row = df_mat.iloc[-1]
                        batch_mat_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'mat4': last_row.get('mat4'),
                            'ma2': last_row.get('ma2'),
                            'ma3': last_row.get('ma3'),
                            'ma4': last_row.get('ma4'),
                            'ma5': last_row.get('ma5'),
                            'ma6': last_row.get('ma6'),
                            'ma7': last_row.get('ma7'),
                            'ma8': last_row.get('ma8'),
                            'fcma2': last_row.get('fcma2'),
                            'fcma3': last_row.get('fcma3'),
                            'fcma4': last_row.get('fcma4'),
                            'fcma5': last_row.get('fcma5'),
                            'fcma6': last_row.get('fcma6'),
                            'fcma7': last_row.get('fcma7'),
                            'fcma8': last_row.get('fcma8'),
                            'sumvalid': last_row.get('sumvalid')
                        })
                        result_display['MAT_sumvalid'] = last_row.get('sumvalid')
                except Exception as e:
                    print(f"计算MAT指标失败 {stock_code}: {e}")
            
            if use_volpos and volpos_calc:
                try:
                    df_volpos = volpos_calc.calculate(df_kline, stock_code, period=period)
                    if len(df_volpos) > 0:
                        last_row = df_volpos.iloc[-1]
                        batch_volpos_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'hi': last_row.get('hi'),
                            'lo': last_row.get('lo'),
                            'bvlevel': last_row.get('bvlevel'),
                            'bvsumrate': last_row.get('bvsumrate')
                        })
                        result_display['volPOS_bvsumrate'] = round(last_row.get('bvsumrate', 0), 2)
                except Exception as e:
                    print(f"计算volPOS指标失败 {stock_code}: {e}")
            
            if use_gblw and gblw_calc and preprocessor:
                try:
                    df_gblw = gblw_calc.calculate(preprocessor)
                    if len(df_gblw) > 0:
                        last_row = df_gblw.iloc[-1]
                        batch_gblw_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'MAFC2': last_row.get('MAFC2'),
                            'MAFC3': last_row.get('MAFC3'),
                            'MAFC4': last_row.get('MAFC4'),
                            'MAFC5': last_row.get('MAFC5'),
                            'MAFC6': last_row.get('MAFC6'),
                            'MAFC7': last_row.get('MAFC7'),
                            'MAFC8': last_row.get('MAFC8'),
                            'SUMFC': last_row.get('SUMFC'),
                            'SUMFCGROW': last_row.get('SUMFCGROW'),
                            'SUMDIR': last_row.get('SUMDIR'),
                            'SUMTYPE': last_row.get('SUMTYPE'),
                            'SUMBENCH1': last_row.get('SUMBENCH1'),
                            'SUMBENCH2': last_row.get('SUMBENCH2'),
                            'SUMBENCH3': last_row.get('SUMBENCH3'),
                            'SUMBENCH4': last_row.get('SUMBENCH4')
                        })
                        result_display['GBLW_sumFC'] = round(last_row.get('SUMFC', 0), 2)
                        result_display['GBLW_sumType'] = last_row.get('SUMTYPE')
                except Exception as e:
                    print(f"计算GBLW指标失败 {stock_code}: {e}")
            
            if use_volume and myvol_calc and preprocessor:
                try:
                    df_myvol = myvol_calc.calculate(preprocessor)
                    if len(df_myvol) > 0:
                        last_row = df_myvol.iloc[-1]
                        batch_myvol_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'vvol': last_row.get('vvol'),
                            'vol5': last_row.get('vol5'),
                            'vol60': last_row.get('vol60')
                        })
                        result_display['vol5'] = round(last_row.get('vol5', 0), 2)
                        result_display['vol60'] = round(last_row.get('vol60', 0), 2)
                except Exception as e:
                    print(f"计算MYVOL指标失败 {stock_code}: {e}")
            
            if use_macd and mymacd_calc and preprocessor:
                try:
                    df_mymacd = mymacd_calc.calculate(preprocessor)
                    if len(df_mymacd) > 0:
                        last_row = df_mymacd.iloc[-1]
                        batch_mymacd_data.append({
                            'code': stock_code,
                            'datetime': trade_date,
                            'period': period,
                            'dif': last_row.get('dif'),
                            'dea': last_row.get('dea'),
                            'macd': last_row.get('macd_bar'),
                            'signal': last_row.get('signal')
                        })
                        result_display['DIF'] = round(last_row.get('dif', 0), 4)
                        result_display['DEA'] = round(last_row.get('dea', 0), 4)
                        result_display['MACD'] = round(last_row.get('macd_bar', 0), 4)
                except Exception as e:
                    print(f"计算MYMACD指标失败 {stock_code}: {e}")
            
            results_display.append(result_display)
            
            if idx % BATCH_SIZE == 0:
                if not stopped:
                    if len(batch_mat_data) > 0:
                        persistence.save_mat_indicators_batch(pd.DataFrame(batch_mat_data), conn)
                        batch_mat_data = []
                    if len(batch_volpos_data) > 0:
                        persistence.save_volpos_indicators_batch(pd.DataFrame(batch_volpos_data), conn)
                        batch_volpos_data = []
                    if len(batch_gblw_data) > 0:
                        persistence.save_gblw_indicators_batch(pd.DataFrame(batch_gblw_data), conn)
                        batch_gblw_data = []
                    if len(batch_myvol_data) > 0:
                        persistence.save_myvol_indicators_batch(pd.DataFrame(batch_myvol_data), conn)
                        batch_myvol_data = []
                    if len(batch_mymacd_data) > 0:
                        persistence.save_mymacd_indicators_batch(pd.DataFrame(batch_mymacd_data), conn)
                        batch_mymacd_data = []
                    print(f"已批量保存 {idx} 只股票的指标")
            
            if progress_callback and idx % PROGRESS_UPDATE_INTERVAL == 0:
                progress_callback(idx, total)
        
        if not stopped:
            if len(batch_mat_data) > 0:
                persistence.save_mat_indicators_batch(pd.DataFrame(batch_mat_data), conn)
            if len(batch_volpos_data) > 0:
                persistence.save_volpos_indicators_batch(pd.DataFrame(batch_volpos_data), conn)
            if len(batch_gblw_data) > 0:
                persistence.save_gblw_indicators_batch(pd.DataFrame(batch_gblw_data), conn)
            if len(batch_myvol_data) > 0:
                persistence.save_myvol_indicators_batch(pd.DataFrame(batch_myvol_data), conn)
            if len(batch_mymacd_data) > 0:
                persistence.save_mymacd_indicators_batch(pd.DataFrame(batch_mymacd_data), conn)
            
            if progress_callback:
                progress_callback(total, total)
    
    finally:
        conn.close()
    
    return pd.DataFrame(results_display)
