import streamlit as st


def show():
    st.header("💹 量化交易 - 白名单管理")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 分组列表")
        group = st.radio("分组", ["全部", "机器人", "算力", "光伏"], label_visibility="collapsed")
        
        st.button("从监控池导入", type="primary")
        st.button("手动添加白名单")
        st.button("删除白名单")
    
    with col2:
        st.markdown("### 白名单标的")
        st.info("表格占位：代码 / 名称 / 分组 / 最大仓位 / 止损价")
