import streamlit as st
import pandas as pd
import sys
import os

src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from .trading_common import show_kline_expander


def show():
    st.header("💹 量化交易 - 持仓管理")
    
    st.markdown("### 持仓列表")
    
    position_data = pd.DataFrame({
        "股票代码": ["600000", "000001", "600519", "300842"],
        "股票名称": ["浦发银行", "平安银行", "贵州茅台", "帝科股份"],
        "持仓数量": [1000, 500, 100, 200],
        "成本价": [8.20, 12.00, 1800.00, 35.50],
        "现价": [8.50, 12.30, 1850.00, 36.80],
        "盈亏": [300, 150, 5000, 260],
        "盈亏比例": [3.66, 2.50, 2.78, 3.66]
    })
    
    for idx, row in position_data.iterrows():
        col_a, col_b, col_c, col_d, col_e, col_f, col_g, col_h = st.columns([1, 2, 1, 1, 1, 1, 1, 1])
        col_a.write(row["股票代码"])
        col_b.write(row["股票名称"])
        col_c.write(str(row["持仓数量"]))
        col_d.write(f"{row['成本价']:.2f}")
        col_e.write(f"{row['现价']:.2f}")
        col_f.write(f"{row['盈亏']:.0f}")
        col_g.write(f"{row['盈亏比例']:.2f}%")
        if col_h.button("查看K线", key=f"view_{row['股票代码']}"):
            st.session_state.show_kline_code = row["股票代码"]
            st.session_state.show_kline_period = "日线"
            st.rerun()
    
    st.warning("⚠️ 止盈止损提醒")
    
    if "show_kline_code" in st.session_state and st.session_state.show_kline_code is not None:
        show_kline_expander(st.session_state.show_kline_code, st.session_state.show_kline_period)
