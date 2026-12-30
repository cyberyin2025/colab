import streamlit as st
import pandas as pd
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(current_dir)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

try:
    from legacy.frontend.kline_echart import plot_kline
    KLINE_ECHART_AVAILABLE = True
except ImportError:
    KLINE_ECHART_AVAILABLE = False

try:
    from legacy.frontend.kline_config_manager import KlineConfigManager
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False

try:
    from legacy.frontend.utils import load_stock_list, search_stocks, load_kline_data
    UTILS_AVAILABLE = True
except ImportError:
    UTILS_AVAILABLE = False

PERIOD_NAME_TO_CODE = {
    "分时图": 0,
    "1分钟": 0,
    "5分钟": 1,
    "15分钟": 2,
    "30分钟": 3,
    "60分钟": 4,
    "日线": 5
}


def show_kline_expander(stock_code, initial_period="日线"):
    with st.expander(f"📊 {stock_code} K线图", expanded=True):
        modal_period = st.selectbox(
            "周期",
            ["分时图", "1分钟", "5分钟", "15分钟", "30分钟", "60分钟", "日线"],
            index=["分时图", "1分钟", "5分钟", "15分钟", "30分钟", "60分钟", "日线"].index(initial_period),
            key=f"exp_period_{stock_code}"
        )
        
        if UTILS_AVAILABLE:
            df = load_kline_data(stock_code, modal_period)
            
            if df is not None and len(df) > 0:
                st.subheader(f"{stock_code} - {modal_period}")
                
                if KLINE_ECHART_AVAILABLE:
                    period_code = PERIOD_NAME_TO_CODE.get(modal_period, 5)
                    chart_config = None
                    if CONFIG_AVAILABLE:
                        config_manager = KlineConfigManager()
                        chart_config = config_manager.get_chart_config("trading")
                    plot_kline(df, stock_code, modal_period, period_code, chart_config)
                else:
                    st.warning("K线图模块不可用，请检查 kline_echart.py 文件")
            else:
                st.warning(f"未找到 {stock_code} 的{modal_period}数据，请检查股票代码或尝试其他周期")
        else:
            st.warning("工具模块不可用，请检查 utils.py 文件")
