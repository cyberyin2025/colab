import streamlit as st

def show_jiangkongchi():
    st.header("📈 盘中监控 - 监控池管理")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 配置区")
        st.markdown("#### 监控池来源")
        source1 = st.checkbox("盘后高分池", value=True)
        source2 = st.checkbox("机器人概念池")
        source3 = st.checkbox("算力概念池")
        source4 = st.checkbox("光伏概念池")
        
        st.button("合并监控池", type="primary")
        st.button("手动添加标的")
        st.button("移除标的")
    
    with col2:
        st.markdown("### 结果区")
        st.info("表格占位：代码 / 名称 / 最新价 / 涨跌幅 / 实时评分 / 状态")
        col_a, col_b, col_c = st.columns(3)
        col_a.metric("监控池总数", "600")
        col_b.metric("机器人概念", "200")
        col_c.metric("算力概念", "180")
