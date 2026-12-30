import streamlit as st

def show_xinhaotixing():
    st.header("📈 盘中监控 - 信号提醒")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 信号类型")
        signal1 = st.checkbox("指标突破/交叉", value=True)
        signal2 = st.checkbox("概念异动", value=True)
        signal3 = st.checkbox("消息面突发", value=False)
        
        st.button("刷新信号", type="primary")
        st.button("导出信号")
    
    with col2:
        st.markdown("### 信号列表")
        st.info("右侧悬浮窗：时间 / 标的 / 信号类型 / 操作")
        st.warning("⚠️ 高优先级信号：桌面弹窗提醒（如金叉+量突破）")
