import streamlit as st
import pandas as pd


def show():
    st.header("💹 量化交易 - 交易日志")
    
    st.markdown("### 筛选条件")
    filter_col1, filter_col2, filter_col3 = st.columns([2, 2, 1])
    with filter_col1:
        st.text_input("股票代码筛选", placeholder="股票代码")
    with filter_col2:
        st.selectbox("交易类型", ["全部", "买入", "卖出", "止盈", "止损", "清仓", "加仓"])
    with filter_col3:
        if st.button("🔄 刷新", use_container_width=True):
            st.success("已刷新")
    
    st.divider()
    
    st.markdown("### 交易记录")
    
    trade_data = pd.DataFrame({
        "时间": ["09:30:15", "09:35:22", "10:15:45", "11:20:10"],
        "股票代码": ["600000", "000001", "600519", "600000"],
        "类型": ["买入", "买入", "卖出", "加仓"],
        "价格": [8.20, 12.00, 1850.00, 8.35],
        "数量": [1000, 500, 100, 500],
        "原因": ["策略信号", "策略信号", "止盈", "趋势确认"]
    })
    
    st.dataframe(trade_data, use_container_width=True)
    
    st.button("导出日志")
    
    st.markdown("---")
    st.markdown("#### 交易统计")
    col_a, col_b, col_c = st.columns(3)
    col_a.metric("总交易次数", "128")
    col_b.metric("胜率", "62%")
    col_c.metric("总盈亏", "+18,500")
