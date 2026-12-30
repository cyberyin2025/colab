import streamlit as st

def show_xuanggu():
    st.header("📊 盘后分析 - 选股结果")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 筛选区")
        min_score, max_score = st.slider("评分区间", 0, 100, (60, 100))
        
        st.markdown("#### 概念筛选")
        concept1 = st.checkbox("机器人")
        concept2 = st.checkbox("算力")
        concept3 = st.checkbox("光伏")
        
        st.button("筛选", type="primary")
        st.button("导出 Excel")
        st.button("加入盘中监控池")
    
    with col2:
        st.markdown("### 结果区")
        st.info("表格占位：代码 / 名称 / 总分 / 概念 / 操作（查看详情 / 加入白名单）")
        st.markdown("#### 标签说明")
        st.markdown("- 🔴 高分池（≥80 分）")
        st.markdown("- 🟡 潜力池（60-80 分）")
