import streamlit as st

def show_huice():
    st.header("📊 盘后分析 - 回测分析")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 参数区")
        start_date = st.date_input("开始日期", value=None)
        end_date = st.date_input("结束日期", value=None)
        initial_capital = st.number_input("初始资金（万）", value=100)
        fee_rate = st.number_input("手续费（%）", value=0.05, format="%.2f")
        
        st.button("开始回测", type="primary")
        st.button("参数优化")
    
    with col2:
        st.markdown("### 结果区")
        st.info("图表占位：收益曲线 / 最大回撤曲线")
        col_a, col_b, col_c, col_d = st.columns(4)
        col_a.metric("年化收益", "15.2%")
        col_b.metric("胜率", "68%")
        col_c.metric("最大回撤", "8.5%")
        col_d.metric("夏普比率", "1.8")
        
        st.info("表格占位：回测交易记录（日期 / 标的 / 方向 / 价格 / 盈亏）")
