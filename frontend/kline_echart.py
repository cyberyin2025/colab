import streamlit as st
import sys
import os
import pandas as pd
import numpy as np

os.environ['PYTHONIOENCODING'] = 'utf-8'

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(current_dir)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

try:
    from indicator.zb import MyMACDCalculator, MYVOLCalculator, GBLWCalculator, VOLPOSCalculator, MATCalculator
    ZHIBIAO_AVAILABLE = True
except ImportError:
    ZHIBIAO_AVAILABLE = False

try:
    from streamlit_echarts import st_echarts
    ECHARTS_AVAILABLE = True
except ImportError:
    ECHARTS_AVAILABLE = False


def calc_indicators(df: pd.DataFrame, period_code: int = 5, chart_config=None) -> pd.DataFrame:
    """
    统一的指标计算函数
    调用 zhibiao 目录下的指标算法
    
    Parameters:
        df: K线数据 DataFrame
        period_code: 周期编号
        chart_config: 图表配置对象（可选），用于按需计算指标
    
    Returns:
        带指标数据的 DataFrame
    """
    df = df.copy()
    
    if not ZHIBIAO_AVAILABLE:
        raise RuntimeError("指标模块不可用")
    
    df_temp = df.rename(columns={
        "close": "close_price",
        "open": "open_price",
        "high": "high_price",
        "low": "low_price"
    })
    
    main_inds = []
    sub_inds = []
    
    if chart_config:
        main_inds = chart_config.main_chart.indicators
        sub_inds = [sc.indicator for sc in chart_config.sub_charts]
    else:
        main_inds = ["MA5", "MA10"]
        sub_inds = ["MACD", "MYVOL"]
    
    if "MACD" in sub_inds:
        macd_calc = MyMACDCalculator()
        macd_calc.set_period(period_code)
        df_result = macd_calc.calc_macd(df_temp)
        df["dif"] = df_result["dif"]
        df["dea"] = df_result["dea"]
        df["macd_bar"] = df_result["macd_bar"]
    
    if "MYVOL" in sub_inds:
        myvol_calc = MYVOLCalculator()
        myvol_calc.set_period(period_code)
        df_result = myvol_calc.calc_vvol(df_temp, period=period_code)
        df_result = myvol_calc.calc_vol_ma(df_result)
        df['vvol'] = df_result['vvol']
        df['vol5'] = df_result['vol5']
        df['vol60'] = df_result['vol60']
    
    if "GBLW" in sub_inds:
        gblw_calc = GBLWCalculator()
        gblw_calc.set_period(period_code)
        df_result = gblw_calc.calc_gblw(df_temp, period=period_code)
        gblw_cols = [col for col in df_result.columns if col not in ['open_price', 'high_price', 'low_price', 'close_price', 'volume']]
        for col in gblw_cols:
            df[col] = df_result[col]
    
    if "VOLPOS" in sub_inds:
        volpos_calc = VOLPOSCalculator()
        volpos_calc.set_period(period_code)
        df_result = volpos_calc.calc_volpos(df_temp, period=period_code)
        volpos_cols = [col for col in df_result.columns if col not in ['open_price', 'high_price', 'low_price', 'close_price', 'volume']]
        for col in volpos_cols:
            df[col] = df_result[col]
    
    if "MAT" in main_inds:
        mat_calc = MATCalculator()
        mat_calc.set_period(period_code)
        df_result = mat_calc.calc_mat(df_temp, period=period_code, show_ma=2)
        mat_cols = [col for col in df_result.columns if col not in ['open_price', 'high_price', 'low_price', 'close_price', 'volume']]
        for col in mat_cols:
            df[col] = df_result[col]
    
    df['ma5'] = df['close'].rolling(5).mean().round(2)
    df['ma10'] = df['close'].rolling(10).mean().round(2)
    df['ma20'] = df['close'].rolling(20).mean().round(2)
    df['ma60'] = df['close'].rolling(60).mean().round(2)
    
    return df


def get_echarts_options(df: pd.DataFrame, code: str, period_name: str, 
                        chart_config=None) -> dict:
    """
    生成统一的 ECharts 配置
    
    Parameters:
        df: 带指标数据的 DataFrame
        code: 股票代码
        period_name: 周期名称
        chart_config: 图表配置对象（ChartConfig）
    
    Returns:
        ECharts options 字典
    """
    df_ech = df.copy()
    
    if period_name == "日线":
        df_ech['time'] = df_ech['date'].astype(str)
    else:
        df_ech['time'] = df_ech['minute_time'].dt.strftime('%Y-%m-%d %H:%M')
    
    df_ech['open'] = df_ech['open'].round(2)
    df_ech['high'] = df_ech['high'].round(2)
    df_ech['low'] = df_ech['low'].round(2)
    df_ech['close'] = df_ech['close'].round(2)
    
    echarts_data = []
    for _, row in df_ech.iterrows():
        open_val = float(f"{row['open']:.2f}") if pd.notna(row['open']) else None
        close_val = float(f"{row['close']:.2f}") if pd.notna(row['close']) else None
        low_val = float(f"{row['low']:.2f}") if pd.notna(row['low']) else None
        high_val = float(f"{row['high']:.2f}") if pd.notna(row['high']) else None
        echarts_data.append([open_val, close_val, low_val, high_val])
    
    ma_configs = {
        "MA5": ("ma5", "#ffaa00"),
        "MA10": ("ma10", "#00aaff"),
        "MA20": ("ma20", "#00ff00"),
        "MA60": ("ma60", "#ff00ff"),
        "MAT": ("ma2", "#ff6b6b")
    }
    
    mat_ma_configs = {
        "ma2": "#808080",
        "ma3": "#808080",
        "ma4": "#808080",
        "ma5": "#808080",
        "ma6": "#808080",
        "ma7": "#808080",
        "ma8": "#808080"
    }
    
    mat_fcma_configs = {
        "fcma2": "#ffffff",
        "fcma3": "#ffff00",
        "fcma4": "#ff00ff",
        "fcma5": "#ff0000",
        "fcma6": "#0000ff",
        "fcma7": "#ffffff",
        "fcma8": "#ff6b6b"
    }
    
    legend_data = ['K线']
    series_config = []
    
    series_config.append({
        "name": "K线",
        "type": "candlestick",
        "data": echarts_data,
        "itemStyle": {
            "color": "#ff4444",
            "color0": "#00cc00",
            "borderColor": "#ff4444",
            "borderColor0": "#00cc00"
        }
    })
    
    if chart_config:
        selected_main_inds = chart_config.main_chart.indicators
    else:
        selected_main_inds = ["MA5", "MA10"]
    
    for ind_code in selected_main_inds:
        if ind_code == "MAT":
            for col_name, color in mat_ma_configs.items():
                if col_name in df_ech.columns:
                    ma_data = []
                    for _, row in df_ech[['time', col_name]].iterrows():
                        val = row[col_name]
                        if pd.notna(val):
                            ma_data.append([row['time'], float(f"{val:.2f}")])
                        else:
                            ma_data.append([row['time'], None])
                    
                    legend_data.append(col_name.upper())
                    series_config.append({
                        "name": col_name.upper(),
                        "type": "line",
                        "data": ma_data,
                        "smooth": True,
                        "lineStyle": {"width": 1, "type": "dashed"},
                        "itemStyle": {"color": color},
                        "connectNulls": False
                    })
            
            for col_name, color in mat_fcma_configs.items():
                if col_name in df_ech.columns:
                    fcma_data = []
                    for _, row in df_ech[['time', col_name]].iterrows():
                        val = row[col_name]
                        if pd.notna(val):
                            fcma_data.append([row['time'], float(f"{val:.2f}")])
                        else:
                            fcma_data.append([row['time'], None])
                    
                    legend_data.append(col_name.upper())
                    series_config.append({
                        "name": col_name.upper(),
                        "type": "line",
                        "data": fcma_data,
                        "smooth": True,
                        "lineStyle": {"width": 2},
                        "itemStyle": {"color": color},
                        "connectNulls": False
                    })
        elif ind_code in ma_configs:
            col_name, color = ma_configs[ind_code]
            ma_data = []
            for _, row in df_ech[['time', col_name]].iterrows():
                val = row[col_name]
                if pd.notna(val):
                    ma_data.append([row['time'], float(f"{val:.2f}")])
                else:
                    ma_data.append([row['time'], None])
            
            legend_data.append(ind_code)
            series_config.append({
                "name": ind_code,
                "type": "line",
                "data": ma_data,
                "smooth": True,
                "lineStyle": {"width": 2},
                "itemStyle": {"color": color},
                "connectNulls": False
            })
    
    sub_charts = []
    sub_chart_names = []
    if chart_config:
        sub_charts = chart_config.sub_charts
        for sc in sub_charts:
            sub_chart_names.append(sc.name)
    else:
        sub_charts = [
            type('obj', (object,), {'indicator': 'MACD', 'name': 'MACD'}),
            type('obj', (object,), {'indicator': 'MYVOL', 'name': '成交量'})
        ]
        sub_chart_names = ['MACD', '成交量']
    
    num_charts = 1 + len(sub_charts)
    
    grid_config = []
    xaxis_config = []
    yaxis_config = []
    
    # 重新计算高度分配
    top_margin = 8          # 顶部留白
    bottom_margin = 5       # 底部留白（给 datazoom）
    chart_gap = 2           # 图表间距
    total_gap = (num_charts - 1) * chart_gap
    available_height = 100 - top_margin - bottom_margin - total_gap
    chart_height = available_height / num_charts
    
    main_height = chart_height
    sub_height = chart_height
    
    current_top = top_margin
    grid_config.append({
        "left": "10%", 
        "right": "8%", 
        "top": f"{current_top}%", 
        "height": f"{main_height}%", 
        "borderColor": "#333333"
    })
    
    xaxis_config.append({
        "type": "category", 
        "data": df_ech['time'].tolist(), 
        "scale": True, 
        "boundaryGap": False, 
        "axisLine": {"onZero": False, "lineStyle": {"color": "#666666"}}, 
        "axisLabel": {"color": "#cccccc"}, 
        "splitLine": {"lineStyle": {"color": "#333333"}}
    })
    
    yaxis_config.append({
        "scale": True, 
        "splitArea": {"show": True, "areaStyle": {"color": ["rgba(50,50,50,0.1)", "rgba(30,30,30,0.1)"]}}, 
        "axisLine": {"lineStyle": {"color": "#666666"}}, 
        "axisLabel": {"color": "#cccccc"}, 
        "splitLine": {"lineStyle": {"color": "#333333"}}
    })
    
    current_top += main_height + chart_gap
    
    for idx, sub_chart in enumerate(sub_charts):
        grid_idx = idx + 1
        sub_name = sub_chart_names[idx] if idx < len(sub_chart_names) else f"副图{idx + 1}"
        
        grid_config.append({
            "left": "10%", 
            "right": "8%", 
            "top": f"{current_top}%", 
            "height": f"{sub_height}%", 
            "borderColor": "#333333"
        })
        
        xaxis_config.append({
            "type": "category", 
            "gridIndex": grid_idx, 
            "data": df_ech['time'].tolist(), 
            "scale": True, 
            "boundaryGap": False, 
            "axisLine": {"onZero": False, "lineStyle": {"color": "#666666"}}, 
            "axisLabel": {"color": "#cccccc"}, 
            "splitLine": {"lineStyle": {"color": "#333333"}}
        })
        
        yaxis_config.append({
            "scale": True, 
            "gridIndex": grid_idx, 
            "axisLine": {"lineStyle": {"color": "#666666"}}, 
            "axisLabel": {"color": "#cccccc"}, 
            "splitLine": {"lineStyle": {"color": "#333333"}}
        })
        
        if sub_chart.indicator == "MACD":
            macd_bar_data = []
            for _, row in df_ech.iterrows():
                macd_bar_val = row.get('macd_bar')
                dif_val = row.get('dif')
                dea_val = row.get('dea')
                
                macd_color = "#ff4444" if (pd.notna(macd_bar_val) and macd_bar_val >= 0) else "#00cc00"
                
                macd_bar_val = float(f"{macd_bar_val:.4f}") if pd.notna(macd_bar_val) else None
                dif_val = float(f"{dif_val:.4f}") if pd.notna(dif_val) else None
                dea_val = float(f"{dea_val:.4f}") if pd.notna(dea_val) else None
                
                macd_bar_data.append([row['time'], macd_bar_val, macd_color])
                dif_data = []
                dea_data = []
            
            for _, row in df_ech.iterrows():
                dif_val = row.get('dif')
                dea_val = row.get('dea')
                
                dif_val = float(f"{dif_val:.4f}") if pd.notna(dif_val) else None
                dea_val = float(f"{dea_val:.4f}") if pd.notna(dea_val) else None
                
                dif_data.append([row['time'], dif_val])
                dea_data.append([row['time'], dea_val])
            
            legend_data.extend(['MACD_BAR', 'DIF', 'DEA'])
            series_config.extend([
                {
                    "name": "MACD_BAR",
                    "type": "bar",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": [{"value": v[1], "itemStyle": {"color": v[2] + "80"}} if pd.notna(v[1]) else {"value": None} for v in macd_bar_data]
                },
                {
                    "name": "DIF",
                    "type": "line",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": dif_data,
                    "smooth": True,
                    "lineStyle": {"width": 2},
                    "itemStyle": {"color": "#ffa500"},
                    "connectNulls": False
                },
                {
                    "name": "DEA",
                    "type": "line",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": dea_data,
                    "smooth": True,
                    "lineStyle": {"width": 2},
                    "itemStyle": {"color": "#800080"},
                    "connectNulls": False
                }
            ])
        
        elif sub_chart.indicator == "MYVOL":
            vol_data = []
            vol5_data = []
            vol60_data = []
            
            for _, row in df_ech.iterrows():
                vol_val = row.get('volume')
                vol5_val = row.get('vol5')
                vol60_val = row.get('vol60')
                
                vol_color = "#ff4444" if (pd.notna(row.get('close')) and pd.notna(row.get('open')) and row['close'] >= row['open']) else "#00cc00"
                
                vol_val = int(vol_val) if pd.notna(vol_val) else None
                vol5_val = float(f"{vol5_val:.2f}") if pd.notna(vol5_val) else None
                vol60_val = float(f"{vol60_val:.2f}") if pd.notna(vol60_val) else None
                
                vol_data.append([row['time'], vol_val, vol_color])
                vol5_data.append([row['time'], vol5_val])
                vol60_data.append([row['time'], vol60_val])
            
            legend_data.extend(['成交量', 'VOL5', 'VOL60'])
            series_config.extend([
                {
                    "name": "成交量",
                    "type": "bar",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": [{"value": v[1], "itemStyle": {"color": v[2] + "80"}} if pd.notna(v[1]) else {"value": None} for v in vol_data]
                },
                {
                    "name": "VOL5",
                    "type": "line",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": vol5_data,
                    "smooth": True,
                    "lineStyle": {"width": 2},
                    "itemStyle": {"color": "#ffffff"},
                    "connectNulls": False
                },
                {
                    "name": "VOL60",
                    "type": "line",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": vol60_data,
                    "smooth": True,
                    "lineStyle": {"width": 2},
                    "itemStyle": {"color": "#ffff00"},
                    "connectNulls": False
                }
            ])
        
        elif sub_chart.indicator == "GBLW":
            gblw_cols = ['SUMFC', 'SUMTYPE', 'HIGHBENCH', 'BASEBENCH', 
                        'SUMBENCH1', 'SUMBENCH2', 'SUMBENCH3', 'SUMBENCH4',
                        'MAFC2', 'MAFC3', 'MAFC4', 'MAFC5', 'MAFC6', 'MAFC7',
                        'DIR2', 'DIR3', 'DIR4', 'DIR5', 'DIR6', 'DIR7']
            
            gblw_colors = {
                'SUMFC': '#808080',
                'SUMFC_UP': '#FF6B6B',
                'SUMFC_DOWN': '#6BFF6B',
                'HIGHBENCH': '#FF0000',
                'BASEBENCH': '#FFFFFF',
                'SUMBENCH1': '#00FF00',
                'SUMBENCH2': '#FFFF00',
                'SUMBENCH3': '#FF00FF',
                'SUMBENCH4': '#FF0000',
                'MAFC2': '#FF6666',
                'MAFC3': '#FFC6C6',
                'MAFC4': '#00FFFF',
                'MAFC5': '#FFA500',
                'MAFC6': '#FFD700',
                'MAFC7': '#C0C0C0'
            }
            
            if 'SUMFC' in df_ech.columns:
                sumfc_data = []
                sumfc_up_data = []
                sumfc_down_data = []
                sumtype_markers = []
                
                for idx, row in df_ech.iterrows():
                    time_val = row['time']
                    sumfc_val = row.get('SUMFC')
                    sumtype_val = row.get('SUMTYPE')
                    
                    sumfc_val = float(f"{sumfc_val:.4f}") if pd.notna(sumfc_val) else None
                    
                    sumfc_data.append([time_val, sumfc_val])
                    
                    if pd.notna(sumtype_val):
                        sumtype_val = int(sumtype_val)
                        if sumtype_val >= 1:
                            sumfc_up_data.append([time_val, sumfc_val])
                            sumfc_down_data.append([time_val, None])
                        elif sumtype_val <= -1:
                            sumfc_down_data.append([time_val, sumfc_val])
                            sumfc_up_data.append([time_val, None])
                        else:
                            sumfc_up_data.append([time_val, None])
                            sumfc_down_data.append([time_val, None])
                        
                        if sumtype_val != 0:
                            marker_size = 5
                            marker_color = '#FFFFFF'
                            if sumtype_val == 2:
                                marker_color = '#FFFFFF'
                                marker_size = 6
                            elif sumtype_val == 3:
                                marker_color = '#FFFF00'
                                marker_size = 7
                            elif sumtype_val == 4:
                                marker_color = '#FF6B6B'
                                marker_size = 7
                            elif sumtype_val >= 5:
                                marker_color = '#FF0000'
                                marker_size = 7
                            elif sumtype_val == -2:
                                marker_color = '#FF8080'
                                marker_size = 6
                            elif sumtype_val == -3:
                                marker_color = '#0000FF'
                                marker_size = 7
                            elif sumtype_val == -4:
                                marker_color = '#6BFF6B'
                                marker_size = 7
                            elif sumtype_val <= -5:
                                marker_color = '#008000'
                                marker_size = 7
                            elif sumtype_val >= 1:
                                marker_color = '#FF6B6B'
                                marker_size = 5
                            elif sumtype_val <= -1:
                                marker_color = '#6BFF6B'
                                marker_size = 5
                            
                            sumtype_markers.append({
                                "name": f"SUMTYPE_{sumtype_val}",
                                "type": "scatter",
                                "xAxisIndex": grid_idx,
                                "yAxisIndex": grid_idx,
                                "data": [[time_val, sumfc_val]],
                                "symbolSize": marker_size,
                                "itemStyle": {"color": marker_color}
                            })
                    else:
                        sumfc_up_data.append([time_val, None])
                        sumfc_down_data.append([time_val, None])
                
                legend_data.append('SUMFC')
                series_config.append({
                    "name": "SUMFC",
                    "type": "line",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": sumfc_data,
                    "smooth": True,
                    "lineStyle": {"width": 1, "type": "dashed"},
                    "itemStyle": {"color": gblw_colors['SUMFC']},
                    "connectNulls": False
                })
                
                legend_data.append('SUMFC_UP')
                series_config.append({
                    "name": "SUMFC_UP",
                    "type": "line",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": sumfc_up_data,
                    "smooth": True,
                    "lineStyle": {"width": 2},
                    "itemStyle": {"color": gblw_colors['SUMFC_UP']},
                    "connectNulls": False
                })
                
                legend_data.append('SUMFC_DOWN')
                series_config.append({
                    "name": "SUMFC_DOWN",
                    "type": "line",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": sumfc_down_data,
                    "smooth": True,
                    "lineStyle": {"width": 2},
                    "itemStyle": {"color": gblw_colors['SUMFC_DOWN']},
                    "connectNulls": False
                })
                
                for marker in sumtype_markers:
                    series_config.append(marker)
                
                for bench_col in ['HIGHBENCH', 'BASEBENCH', 'SUMBENCH1', 'SUMBENCH2', 'SUMBENCH3', 'SUMBENCH4']:
                    if bench_col in df_ech.columns:
                        bench_val = df_ech[bench_col].iloc[0]
                        if pd.notna(bench_val):
                            legend_data.append(bench_col)
                            series_config.append({
                                "name": bench_col,
                                "type": "line",
                                "xAxisIndex": grid_idx,
                                "yAxisIndex": grid_idx,
                                "data": [[row['time'], float(bench_val)] for _, row in df_ech.iterrows()],
                                "lineStyle": {"width": 1, "type": "dashed"},
                                "itemStyle": {"color": gblw_colors[bench_col]},
                                "connectNulls": False
                            })
                
                for mafcx in range(2, 8):
                    col_name = f'MAFC{mafcx}'
                    dir_col = f'DIR{mafcx}'
                    if col_name in df_ech.columns:
                        mafc_data = []
                        for _, row in df_ech.iterrows():
                            val = row.get(col_name)
                            val = float(f"{val:.4f}") if pd.notna(val) else None
                            mafc_data.append([row['time'], val])
                        
                        legend_data.append(col_name)
                        line_width = 1 if mafcx in [2, 5, 6, 7] else 2
                        line_type = "dashed" if mafcx in [6, 7] else "solid"
                        series_config.append({
                            "name": col_name,
                            "type": "line",
                            "xAxisIndex": grid_idx,
                            "yAxisIndex": grid_idx,
                            "data": mafc_data,
                            "smooth": True,
                            "lineStyle": {"width": line_width, "type": line_type},
                            "itemStyle": {"color": gblw_colors[col_name]},
                            "connectNulls": False
                        })
        
        elif sub_chart.indicator == "VOLPOS":
            if 'bvsumrate' in df_ech.columns:
                bvsumrate_data = []
                for _, row in df_ech.iterrows():
                    bvsumrate_val = row.get('bvsumrate')
                    bvsumrate_val = float(f"{bvsumrate_val:.2f}") if pd.notna(bvsumrate_val) else None
                    bvsumrate_data.append([row['time'], bvsumrate_val])
                
                legend_data.append('筹码集中度')
                series_config.append({
                    "name": "筹码集中度",
                    "type": "line",
                    "xAxisIndex": grid_idx,
                    "yAxisIndex": grid_idx,
                    "data": bvsumrate_data,
                    "smooth": True,
                    "lineStyle": {"width": 2},
                    "itemStyle": {"color": "#ff00ff"},
                    "connectNulls": False
                })
                
                for ref_line in [25, 50, 75]:
                    legend_data.append(f'{ref_line}')
                    series_config.append({
                        "name": f'{ref_line}',
                        "type": "line",
                        "xAxisIndex": grid_idx,
                        "yAxisIndex": grid_idx,
                        "data": [[row['time'], float(ref_line)] for _, row in df_ech.iterrows()],
                        "lineStyle": {"width": 1.5, "type": "dashed"},
                        "itemStyle": {"color": "#ff6b6b" if ref_line == 75 else "#6bff6b" if ref_line == 25 else "#6b6bff"},
                        "connectNulls": False
                    })
        
        current_top += sub_height + chart_gap
    
    datazoom_config = [
        {"type": "inside", "xAxisIndex": list(range(num_charts)), "start": 50, "end": 100},
        {"show": True, "xAxisIndex": list(range(num_charts)), "type": "slider", "bottom": "3%", "start": 50, "end": 100, "borderColor": "#333333", "textStyle": {"color": "#cccccc"}, "fillerStyle": {"color": "rgba(100,100,100,0.2)"}, "handleStyle": {"color": "#666666"}}
    ]
    
    base_height = 500
    height_per_sub = 180
    if chart_config:
        base_height = getattr(chart_config, 'base_height', 500)
        height_per_sub = getattr(chart_config, 'sub_height_per', 180)
    chart_height = f"{base_height + len(sub_charts) * height_per_sub}px"
    
    graphic_elements = []
    sub_top = top_margin + main_height + chart_gap
    for idx, name in enumerate(sub_chart_names):
        graphic_elements.append({
            "type": "text",
            "left": "10%",
            "top": f"{sub_top + idx * (sub_height + chart_gap) + 0.5}%",
            "style": {
                "text": name,
                "fontSize": 14,
                "fontWeight": "bold",
                "fill": "#ffffff"
            }
        })
    
    options = {
        "backgroundColor": "#000000",
        "title": {"text": f"{code} {period_name}", "left": "0", "textStyle": {"color": "#ffffff"}},
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "cross"},
            "backgroundColor": "rgba(50,50,50,0.9)",
            "textStyle": {"color": "#ffffff"}
        },
        "legend": {
            "data": legend_data,
            "top": 10,
            "textStyle": {"color": "#ffffff"}
        },
        "grid": grid_config,
        "xAxis": xaxis_config,
        "yAxis": yaxis_config,
        "dataZoom": datazoom_config,
        "series": series_config,
        "graphic": graphic_elements
    }
    
    return options, chart_height


def plot_kline(df: pd.DataFrame, code: str, period_name: str, 
               period_code: int = 5, chart_config=None):
    """
    统一的 K 线图绘制函数
    
    Parameters:
        df: K线数据 DataFrame
        code: 股票代码
        period_name: 周期名称
        period_code: 周期编号
        chart_config: 图表配置对象（ChartConfig）
    """
    if not ECHARTS_AVAILABLE:
        st.error("ECharts 未安装，请运行：pip install streamlit-echarts")
        return False
    
    if not ZHIBIAO_AVAILABLE:
        st.error("指标模块不可用，请检查 zhibiao 目录下的文件")
        return False
    
    try:
        df_with_indicators = calc_indicators(df, period_code, chart_config)
        options, chart_height = get_echarts_options(df_with_indicators, code, period_name, chart_config)
        st_echarts(options=options, height=chart_height)
        return True
    except Exception as e:
        st.error(f"绘图失败: {e}")
        import traceback
        st.error(traceback.format_exc())
        return False
