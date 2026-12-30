import streamlit as st

def show_shishipingfen():
    st.header("📈 盘中监控 - 实时评分")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 筛选区")
        score_threshold = st.slider("评分阈值", 0, 100, 65)
        
        st.markdown("#### 状态筛选")
        status1 = st.checkbox("持续达标")
        status2 = st.checkbox("新增达标")
        status3 = st.checkbox("退出达标")
    
    with col2:
        st.markdown("### 达标标的列表")
        st.info("表格占位：按概念分组的达标标的列表")
        st.markdown("#### 评分变化高亮")
        st.markdown("- 🔴 新增达标")
        st.markdown("- 🟢 持续达标")
        st.markdown("- 🟡 退出达标")
