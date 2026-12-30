import streamlit as st
import sys
import os
import pandas as pd
import tempfile
import json
import plotly.graph_objects as go
from plotly.subplots import make_subplots

try:
    from streamlit_echarts import st_echarts
    ECHARTS_AVAILABLE = True
except ImportError:
    ECHARTS_AVAILABLE = False

os.environ['PYTHONIOENCODING'] = 'utf-8'

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(current_dir)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from shared.tdxdata.db_config import get_db_path
import duckdb

try:
    import mplfinance as mpf
    MPLFINANCE_AVAILABLE = True
except ImportError:
    MPLFINANCE_AVAILABLE = False

try:
    import pyqtgraph as pg
    import numpy as np
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtGui import QPainter
    from PyQt5.QtCore import Qt
    PYQTGRAPH_AVAILABLE = True
except ImportError:
    PYQTGRAPH_AVAILABLE = False

LIGHTWEIGHT_AVAILABLE = True


PERIOD_OPTIONS = {
    0: "1分钟",
    1: "5分钟",
    2: "15分钟",
    3: "30分钟",
    4: "60分钟",
    5: "日线"
}

PERIOD_TABLE_MAP = {
    0: "kline_1min",
    1: "kline_5min",
    2: "kline_5min",
    3: "kline_5min",
    4: "kline_5min",
    5: "kline_daily"
}

PERIOD_AGG_MAP = {
    0: 1,
    1: 1,
    2: 3,
    3: 6,
    4: 12,
    5: 0
}


def complete_stock_code(code: str) -> str:
    """自动补全股票代码前缀"""
    code = code.strip().lower()
    
    if len(code) == 6 and code.isdigit():
        if code.startswith('6'):
            return f'sh{code}'
        elif code.startswith('0') or code.startswith('3'):
            return f'sz{code}'
        elif code.startswith('8') or code.startswith('9'):
            return f'bj{code}'
    
    return code


def load_from_table(code: str, table_name: str, units: int = 500):
    """从指定表加载数据"""
    try:
        db_path = get_db_path()
        conn = duckdb.connect(db_path)
        
        date_col = 'trade_date'
        
        limit = units * 50 if 'min' in table_name else units * 20
        
        if 'min' in table_name:
            query = f"""
                SELECT {date_col} as date, minute_time, open, high, low, close, volume, amount
                FROM {table_name}
                WHERE code = '{code}'
                ORDER BY minute_time DESC
                LIMIT {limit}
            """
            df = conn.execute(query).fetchdf()
            df = df.sort_values("minute_time").reset_index(drop=True)
        else:
            query = f"""
                SELECT {date_col} as date, open, high, low, close, volume, amount
                FROM {table_name}
                WHERE code = '{code}'
                ORDER BY {date_col} DESC
                LIMIT {limit}
            """
            df = conn.execute(query).fetchdf()
            df = df.sort_values("date").reset_index(drop=True)
            df['minute_time'] = pd.to_datetime(df['date'])
        
        conn.close()
        
        if len(df) == 0:
            return None
        
        return df
        
    except Exception as e:
        st.error(f"从 {table_name} 加载数据失败: {e}")
        return None


def aggregate_kline(df: pd.DataFrame, agg_count: int) -> pd.DataFrame:
    """聚合K线数据"""
    if agg_count <= 1 or len(df) == 0:
        return df
    
    df = df.copy().reset_index(drop=True)
    result = []
    
    for i in range(0, len(df), agg_count):
        chunk = df.iloc[i:i + agg_count]
        if len(chunk) == 0:
            continue
        
        result.append({
            'date': chunk.iloc[-1]['date'],
            'minute_time': chunk.iloc[-1]['minute_time'],
            'open': chunk.iloc[0]['open'],
            'high': chunk['high'].max(),
            'low': chunk['low'].min(),
            'close': chunk.iloc[-1]['close'],
            'volume': chunk['volume'].sum(),
            'amount': chunk['amount'].sum()
        })
    
    return pd.DataFrame(result)


def load_data(code: str, period: int, units: int = 500):
    """加载数据"""
    code = complete_stock_code(code)
    
    table_name = PERIOD_TABLE_MAP[period]
    agg_count = PERIOD_AGG_MAP[period]
    
    df = load_from_table(code, table_name, units)
    
    if df is None:
        return None
    
    if agg_count > 1:
        df = aggregate_kline(df, agg_count)
        df = df.tail(units).reset_index(drop=True)
    elif agg_count == 1 and len(df) > units:
        df = df.tail(units).reset_index(drop=True)
    
    df['datetime'] = df['minute_time']
    
    return df


def plot_kline_with_plotly(df, code, period_name):
    """使用 Plotly 绘制 K 线图"""
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, 
                        vertical_spacing=0.03,
                        row_heights=[0.7, 0.3])
    
    if period_name == "日线":
        x_data = df['date']
    else:
        x_labels = [str(t) for t in df['minute_time']]
        df['x_label'] = x_labels
        x_data = df['x_label']
    
    fig.add_trace(go.Candlestick(
        x=x_data,
        open=df['open'],
        high=df['high'],
        low=df['low'],
        close=df['close'],
        name='K线',
        increasing_line_color='#ff4444',
        decreasing_line_color='#00cc00'
    ), row=1, col=1)
    
    colors = ['#ff4444' if row['close'] >= row['open'] else '#00cc00' for _, row in df.iterrows()]
    fig.add_trace(go.Bar(
        x=x_data,
        y=df['volume'],
        name='成交量',
        marker_color=colors
    ), row=2, col=1)
    
    fig.update_layout(
        title=f"{code} {period_name} K线图",
        height=600,
        showlegend=False,
        xaxis_rangeslider_visible=False,
        plot_bgcolor='#080808',
        paper_bgcolor='#080808',
        font=dict(color='#d0d0d0')
    )
    
    fig.update_xaxes(showgrid=True, gridcolor='#222222')
    fig.update_yaxes(showgrid=True, gridcolor='#222222')
    
    if period_name != "日线":
        fig.update_xaxes(type='category', row=1, col=1)
        fig.update_xaxes(type='category', row=2, col=1)
    
    return fig


def plot_kline_with_mplfinance(df, code, period_name):
    """使用 mplfinance 绘制 K 线图"""
    if not MPLFINANCE_AVAILABLE:
        return None
    
    try:
        temp_dir = tempfile.gettempdir()
        temp_file = os.path.join(temp_dir, f"kline_{code}_{period_name}.png")
        
        df_mpl = df.copy()
        df_mpl = df_mpl.rename(columns={
            'open': 'Open',
            'high': 'High',
            'low': 'Low',
            'close': 'Close',
            'volume': 'Volume'
        })
        df_mpl = df_mpl.set_index('datetime')
        
        mc = mpf.make_marketcolors(
            up='red',
            down='green',
            edge='inherit',
            wick='inherit',
            volume='inherit'
        )
        
        s = mpf.make_mpf_style(
            base_mpf_style='yahoo',
            marketcolors=mc,
            gridcolor='#222222',
            y_on_right=False,
            rc={'axes.facecolor': '#080808', 'figure.facecolor': '#080808'}
        )
        
        mpf.plot(
            df_mpl,
            type='candle',
            volume=True,
            mav=(5, 10, 20),
            style=s,
            title=f'{code} {period_name} K线图',
            ylabel='Price',
            ylabel_lower='Volume',
            figratio=(14, 8),
            savefig=temp_file
        )
        
        return temp_file
        
    except Exception as e:
        st.error(f"mplfinance 绘图失败: {e}")
        return None


def plot_kline_with_lightweight(df, code, period_name):
    """使用 lightweight-charts 绘制 K 线图"""
    if not LIGHTWEIGHT_AVAILABLE:
        return None
    
    try:
        temp_dir = tempfile.gettempdir()
        temp_file = os.path.join(temp_dir, f"kline_{code}_{period_name}.html")
        
        df_lw = df.copy()
        
        if period_name == "日线":
            df_lw['time'] = df_lw['date'].astype(str)
        else:
            df_lw['time'] = df_lw['minute_time'].dt.strftime('%Y-%m-%d')
        
        df_lw['ma5'] = df_lw['close'].rolling(5).mean()
        df_lw['ma10'] = df_lw['close'].rolling(10).mean()
        
        chart_data = df_lw[['time', 'open', 'high', 'low', 'close', 'volume', 'ma5', 'ma10']].to_dict('records')
        
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{code} {period_name} K线图</title>
    <script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"></script>
    <style>
        body {{
            margin: 0;
            padding: 0;
            background: #131722;
        }}
        #chart {{
            width: 100%;
            height: 600px;
        }}
    </style>
</head>
<body>
    <div id="chart"></div>
    <script>
        const chart = LightweightCharts.createChart(document.getElementById('chart'), {{
            width: document.getElementById('chart').clientWidth,
            height: 600,
            layout: {{
                background: {{ color: '#131722' }},
                textColor: '#d1d4dc',
            }},
            grid: {{
                vertLines: {{ color: '#2B2B43' }},
                horzLines: {{ color: '#2B2B43' }},
            }},
            rightPriceScale: {{
                borderColor: '#485c7b',
            }},
            timeScale: {{
                borderColor: '#485c7b',
            }},
        }});
        
        const candleSeries = chart.addCandlestickSeries({{
            upColor: '#ff4444',
            downColor: '#00cc00',
            borderDownColor: '#00cc00',
            borderUpColor: '#ff4444',
            wickDownColor: '#00cc00',
            wickUpColor: '#ff4444',
        }});
        
        const data = {json.dumps(chart_data)};
        
        const candleData = data.map(d => ({{
            time: d.time,
            open: Number(d.open),
            high: Number(d.high),
            low: Number(d.low),
            close: Number(d.close),
        }}));
        
        candleSeries.setData(candleData);
        
        const ma5Series = chart.addLineSeries({{
            color: '#ffaa00',
            lineWidth: 2,
        }});
        const ma5Data = data.filter(d => d.ma5 != null && !isNaN(d.ma5)).map(d => ({{
            time: d.time,
            value: Number(d.ma5),
        }}));
        if (ma5Data.length > 0) {{
            ma5Series.setData(ma5Data);
        }}
        
        const ma10Series = chart.addLineSeries({{
            color: '#00aaff',
            lineWidth: 2,
        }});
        const ma10Data = data.filter(d => d.ma10 != null && !isNaN(d.ma10)).map(d => ({{
            time: d.time,
            value: Number(d.ma10),
        }}));
        if (ma10Data.length > 0) {{
            ma10Series.setData(ma10Data);
        }}
        
        window.addEventListener('resize', () => {{
            chart.applyOptions({{ width: document.getElementById('chart').clientWidth }});
        }});
    </script>
</body>
</html>
        """
        
        with open(temp_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return temp_file
        
    except Exception as e:
        st.error(f"lightweight-charts 绘图失败: {e}")
        import traceback
        st.error(traceback.format_exc())
        return None


def plot_kline_with_pyqtgraph(df, code, period_name):
    """使用 PyQtGraph 绘制 K 线图"""
    if not PYQTGRAPH_AVAILABLE:
        return None
    
    try:
        temp_dir = tempfile.gettempdir()
        temp_file = os.path.join(temp_dir, f"kline_{code}_{period_name}.png")
        
        df_pg = df.copy()
        
        x = np.arange(len(df_pg))
        opens = df_pg['open'].values
        highs = df_pg['high'].values
        lows = df_pg['low'].values
        closes = df_pg['close'].values
        volumes = df_pg['volume'].values
        
        ma5 = df_pg['close'].rolling(5).mean().values
        ma10 = df_pg['close'].rolling(10).mean().values
        
        app = QApplication.instance()
        if app is None:
            app = QApplication(sys.argv)
        
        pg.setConfigOption('background', '#080808')
        pg.setConfigOption('foreground', '#d0d0d0')
        
        win = pg.GraphicsLayoutWidget(show=False, size=(1200, 800))
        
        p1 = win.addPlot(row=0, col=0, title=f"{code} {period_name} K线图")
        p1.showGrid(x=True, y=True, alpha=0.3)
        p1.setLabel('left', 'Price')
        p1.hideAxis('bottom')
        
        p2 = win.addPlot(row=1, col=0)
        p2.showGrid(x=True, y=True, alpha=0.3)
        p2.setLabel('left', 'Volume')
        p2.setLabel('bottom', 'Index')
        p2.setXLink(p1)
        
        is_up = closes >= opens
        
        body_height = np.abs(closes - opens)
        body_bottom = np.minimum(opens, closes)
        
        body_colors = ['#ff4444' if u else '#00cc00' for u in is_up]
        
        body_bars = pg.BarGraphItem(
            x=x,
            height=body_height,
            bottom=body_bottom,
            width=0.6,
            brushes=[pg.mkBrush(c) for c in body_colors],
            pens=[pg.mkPen(c) for c in body_colors]
        )
        p1.addItem(body_bars)
        
        shadow_lines_up = []
        shadow_lines_down = []
        
        for i in range(len(x)):
            xi = x[i]
            open_i = opens[i]
            high_i = highs[i]
            low_i = lows[i]
            close_i = closes[i]
            is_up_i = is_up[i]
            
            color = '#ff4444' if is_up_i else '#00cc00'
            
            body_top = max(open_i, close_i)
            body_bottom_i = min(open_i, close_i)
            
            upper_shadow = pg.PlotDataItem(
                [xi, xi], [body_top, high_i],
                pen=pg.mkPen(color, width=1.5)
            )
            p1.addItem(upper_shadow)
            
            lower_shadow = pg.PlotDataItem(
                [xi, xi], [body_bottom_i, low_i],
                pen=pg.mkPen(color, width=1.5)
            )
            p1.addItem(lower_shadow)
        
        ma5_not_nan = ~np.isnan(ma5)
        if np.any(ma5_not_nan):
            ma5_line = pg.PlotDataItem(
                x[ma5_not_nan], ma5[ma5_not_nan],
                pen=pg.mkPen('#ffaa00', width=2),
                name='MA5'
            )
            p1.addItem(ma5_line)
        
        ma10_not_nan = ~np.isnan(ma10)
        if np.any(ma10_not_nan):
            ma10_line = pg.PlotDataItem(
                x[ma10_not_nan], ma10[ma10_not_nan],
                pen=pg.mkPen('#00aaff', width=2),
                name='MA10'
            )
            p1.addItem(ma10_line)
        
        vol_colors = ['#ff444480' if u else '#00cc0080' for u in is_up]
        vol_bars = pg.BarGraphItem(
            x=x,
            height=volumes,
            width=0.6,
            brushes=[pg.mkBrush(c) for c in vol_colors],
            pens=[pg.mkPen(c) for c in vol_colors]
        )
        p2.addItem(vol_bars)
        
        win.show()
        app.processEvents()
        
        pixmap = win.grab()
        pixmap.save(temp_file, 'PNG')
        
        win.hide()
        
        return temp_file
        
    except Exception as e:
        st.error(f"PyQtGraph 绘图失败: {e}")
        import traceback
        st.error(traceback.format_exc())
        return None


def plot_kline_with_echarts(df, code, period_name):
    """使用 ECharts 绘制 K 线图"""
    if not ECHARTS_AVAILABLE:
        return False
    
    try:
        df_ech = df.copy()
        
        if period_name == "日线":
            df_ech['time'] = df_ech['date'].astype(str)
        else:
            df_ech['time'] = df_ech['minute_time'].dt.strftime('%Y-%m-%d %H:%M')
        
        df_ech['ma5'] = df_ech['close'].rolling(5).mean().round(2)
        df_ech['ma10'] = df_ech['close'].rolling(10).mean().round(2)
        
        df_ech['open'] = df_ech['open'].round(2)
        df_ech['high'] = df_ech['high'].round(2)
        df_ech['low'] = df_ech['low'].round(2)
        df_ech['close'] = df_ech['close'].round(2)
        
        echarts_data = []
        for _, row in df_ech.iterrows():
            echarts_data.append([
                float(f"{row['open']:.2f}"),
                float(f"{row['close']:.2f}"),
                float(f"{row['low']:.2f}"),
                float(f"{row['high']:.2f}")
            ])
        
        ma5_data = []
        for _, row in df_ech[['time', 'ma5']].dropna().iterrows():
            ma5_data.append([row['time'], float(f"{row['ma5']:.2f}")])
        
        ma10_data = []
        for _, row in df_ech[['time', 'ma10']].dropna().iterrows():
            ma10_data.append([row['time'], float(f"{row['ma10']:.2f}")])
        
        options = {
            "title": {"text": f"{code} {period_name} K线图", "left": "0"},
            "tooltip": {
                "trigger": "axis",
                "axisPointer": {"type": "cross"}
            },
            "legend": {
                "data": ['K线', 'MA5', 'MA10'],
                "top": 10
            },
            "grid": [
                {"left": "10%", "right": "8%", "height": "50%"},
                {"left": "10%", "right": "8%", "top": "63%", "height": "16%"}
            ],
            "xAxis": [
                {"type": "category", "data": df_ech['time'].tolist(), "scale": True, "boundaryGap": False, "axisLine": {"onZero": False}},
                {"type": "category", "gridIndex": 1, "data": df_ech['time'].tolist(), "scale": True, "boundaryGap": False, "axisLine": {"onZero": False}, "position": "bottom"}
            ],
            "yAxis": [
                {"scale": True, "splitArea": {"show": True}},
                {"scale": True, "gridIndex": 1, "splitNumber": 2, "axisLabel": {"formatter": "{value}"}}
            ],
            "dataZoom": [
                {"type": "inside", "xAxisIndex": [0, 1], "start": 50, "end": 100},
                {"show": True, "xAxisIndex": [0, 1], "type": "slider", "bottom": "10%", "start": 50, "end": 100}
            ],
            "series": [
                {
                    "name": "K线",
                    "type": "candlestick",
                    "data": echarts_data,
                    "itemStyle": {
                        "color": "#ff4444",
                        "color0": "#00cc00",
                        "borderColor": "#ff4444",
                        "borderColor0": "#00cc00"
                    }
                },
                {
                    "name": "MA5",
                    "type": "line",
                    "data": ma5_data,
                    "smooth": True,
                    "lineStyle": {"width": 2},
                    "itemStyle": {"color": "#ffaa00"}
                },
                {
                    "name": "MA10",
                    "type": "line",
                    "data": ma10_data,
                    "smooth": True,
                    "lineStyle": {"width": 2},
                    "itemStyle": {"color": "#00aaff"}
                },
                {
                    "name": "成交量",
                    "type": "bar",
                    "xAxisIndex": 1,
                    "yAxisIndex": 1,
                    "data": df_ech['volume'].tolist(),
                    "itemStyle": {
                        "color": "#ff444480"
                    }
                }
            ]
        }
        
        st_echarts(options=options, height="600px")
        
        return True
        
    except Exception as e:
        st.error(f"ECharts 绘图失败: {e}")
        import traceback
        st.error(traceback.format_exc())
        return False


def show():
    st.markdown("""
        <style>
        .card {
            background: white;
            border-radius: 10px;
            padding: 20px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.08);
            margin-bottom: 20px;
        }
        .panel-header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 12px 16px;
            border-radius: 8px 8px 0 0;
            margin: -20px -20px 20px -20px;
        }
        .panel-header h3 {
            margin: 0;
            font-size: 15px;
            font-weight: 600;
        }
        </style>
    """, unsafe_allow_html=True)
    
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("""
        <div class="panel-header">
            <h3>🧪 K线图测试界面</h3>
        </div>
    """, unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 1, 1])
    
    with col1:
        stock_code = st.text_input("股票代码", value="300842", max_chars=6)
    
    with col2:
        period_option = st.selectbox(
            "选择周期",
            options=list(PERIOD_OPTIONS.values()),
            index=5
        )
    
    with col3:
        plot_lib = st.selectbox(
            "绘图库",
            options=["Plotly", "mplfinance", "Lightweight Charts", "PyQtGraph", "ECharts"],
            index=0
        )
    
    period_code = [k for k, v in PERIOD_OPTIONS.items() if v == period_option][0]
    
    if st.button("绘制K线图", type="primary", width="stretch"):
        if not stock_code or len(stock_code) != 6 or not stock_code.isdigit():
            st.error("请输入6位数字的股票代码")
        else:
            with st.spinner("正在加载数据并绘制K线图..."):
                df = load_data(stock_code, period_code, units=500)
                
                if df is not None and len(df) > 0:
                    st.success(f"成功加载 {len(df)} 条数据")
                    
                    if plot_lib == "Plotly":
                        fig = plot_kline_with_plotly(df, stock_code, period_option)
                        st.plotly_chart(fig, width="stretch")
                    elif plot_lib == "mplfinance":
                        if MPLFINANCE_AVAILABLE:
                            img_path = plot_kline_with_mplfinance(df, stock_code, period_option)
                            if img_path and os.path.exists(img_path):
                                st.image(img_path, width="stretch")
                        else:
                            st.error("mplfinance 未安装，请运行：pip install mplfinance")
                    elif plot_lib == "PyQtGraph":
                        if PYQTGRAPH_AVAILABLE:
                            img_path = plot_kline_with_pyqtgraph(df, stock_code, period_option)
                            if img_path and os.path.exists(img_path):
                                st.image(img_path, width="stretch")
                        else:
                            st.error("PyQtGraph 未安装，请运行：pip install pyqtgraph pyqt5")
                    elif plot_lib == "ECharts":
                        if ECHARTS_AVAILABLE:
                            success = plot_kline_with_echarts(df, stock_code, period_option)
                            if not success:
                                st.error("ECharts 渲染失败")
                        else:
                            st.error("ECharts 未安装，请运行：pip install streamlit-echarts")
                    else:
                        html_path = plot_kline_with_lightweight(df, stock_code, period_option)
                        if html_path and os.path.exists(html_path):
                            with open(html_path, 'r', encoding='utf-8') as f:
                                html_content = f.read()
                            st.components.v1.html(html_content, height=650)
                        
                    with st.expander("查看数据详情"):
                        st.dataframe(df.tail(50), width="stretch")
                else:
                    st.error(f"未找到 {stock_code} 的{period_option}数据")
    
    st.divider()
    
    st.markdown("### 使用说明")
    info_text = """
        - **股票代码**：输入6位数字的股票代码（如300842）
        - **选择周期**：支持日线、5分钟、15分钟、30分钟、60分钟
        - **分钟线数据**：15/30/60分钟线从5分钟表聚合生成
        - **绘图库**：
          - Plotly：交互式，支持缩放平移
          - mplfinance：专业金融图表，带均线
          - Lightweight Charts：TradingView 开源库，性能优秀
          - PyQtGraph：高性能科学绘图库
          - ECharts：百度开源库，功能强大
    """
    
    install_tips = []
    if not MPLFINANCE_AVAILABLE:
        install_tips.append("mplfinance：`pip install mplfinance`")
    if not PYQTGRAPH_AVAILABLE:
        install_tips.append("PyQtGraph：`pip install pyqtgraph pyqt5`")
    if not ECHARTS_AVAILABLE:
        install_tips.append("ECharts：`pip install streamlit-echarts`")
    
    if install_tips:
        info_text += "\n\n💡 提示：要使用以下库，请运行对应命令：\n" + "\n".join([f"  - {tip}" for tip in install_tips])
    
    st.info(info_text)
    
    st.divider()
    
    st.markdown('</div>', unsafe_allow_html=True)
