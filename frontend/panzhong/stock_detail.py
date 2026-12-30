import streamlit as st

def show_biaodixiangqing():
    st.header("📈 盘中监控 - 标的详情")
    
    st.info("点击标的后弹窗：上半部分图表（分时+指标），下半部分数据（评分/指标值/操作按钮）")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.markdown("### 图表区域")
        st.info("分时图 / 分钟K线")
        st.info("实时指标数值")
    
    with col2:
        st.markdown("### 数据区域")
        st.info("评分明细")
        st.button("加入交易白名单", type="primary")
