import streamlit as st

def show_rizhi():
    st.header("⚙️ 系统管理 - 日志查看")
    
    st.markdown("### 筛选条件")
    log_type = st.selectbox("日志类型", ["全部", "操作日志", "交易日志", "系统日志"])
    start_date = st.date_input("开始日期")
    end_date = st.date_input("结束日期")
    
    st.divider()
    
    st.markdown("### 日志列表")
    st.info("表格占位：时间 / 类型 / 用户 / 内容 / 详情")
    
    st.button("查询", type="primary")
    st.button("导出日志")
