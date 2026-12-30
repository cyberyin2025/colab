import streamlit as st
import pandas as pd


def show():
    st.header("💹 量化交易 - 股票池")
    
    if "stock_pool_type" not in st.session_state:
        st.session_state.stock_pool_type = "white_list"
    
    pool_col1, pool_col2, pool_col3, pool_col4 = st.columns(4)
    with pool_col1:
        if st.button("白名单", key="pool_white", use_container_width=True, type="primary" if st.session_state.stock_pool_type == "white_list" else "secondary"):
            st.session_state.stock_pool_type = "white_list"
            st.rerun()
    with pool_col2:
        if st.button("绿名单", key="pool_green", use_container_width=True, type="primary" if st.session_state.stock_pool_type == "green_list" else "secondary"):
            st.session_state.stock_pool_type = "green_list"
            st.rerun()
    with pool_col3:
        if st.button("黄名单", key="pool_yellow", use_container_width=True, type="primary" if st.session_state.stock_pool_type == "yellow_list" else "secondary"):
            st.session_state.stock_pool_type = "yellow_list"
            st.rerun()
    with pool_col4:
        if st.button("候选池", key="pool_candidate", use_container_width=True, type="primary" if st.session_state.stock_pool_type == "candidate_pool" else "secondary"):
            st.session_state.stock_pool_type = "candidate_pool"
            st.rerun()
    
    st.divider()
    
    add_col1, add_col2 = st.columns([3, 1])
    with add_col1:
        new_stock = st.text_input("添加股票代码", placeholder="输入股票代码 (支持逗号/空格/换行)")
    with add_col2:
        if st.button("添加", use_container_width=True):
            if new_stock:
                st.success(f"已添加股票: {new_stock}")
    
    st.divider()
    
    stock_pool_data = pd.DataFrame({
        "选择": [False, False, False, False, False],
        "股票代码": ["600000", "000001", "600519", "000858", "601318"],
        "股票名称": ["浦发银行", "平安银行", "贵州茅台", "五粮液", "中国平安"]
    })
    
    edited_df = st.data_editor(stock_pool_data, use_container_width=True, num_rows="dynamic")
    
    action_col1, action_col2 = st.columns(2)
    with action_col1:
        if st.button("导入文件", use_container_width=True):
            st.info("导入功能开发中...")
    with action_col2:
        if st.button("删除选中", use_container_width=True):
            st.warning("删除功能开发中...")
