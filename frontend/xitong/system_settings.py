import streamlit as st


def show():
    st.header("⚙️ 系统管理 - 系统设置")
    
    st.markdown("""
        <style>
        .section-box {
            background: #f8f9fa;
            padding: 16px;
            border-radius: 8px;
            margin-bottom: 16px;
        }
        .section-box h4 {
            margin-top: 0;
            margin-bottom: 12px;
            font-size: 14px;
            font-weight: 600;
            color: #495057;
        }
        </style>
    """, unsafe_allow_html=True)
    
    st.markdown('<div class="section-box">', unsafe_allow_html=True)
    st.markdown("#### 账户刷新设置")
    st.selectbox("刷新模式", ["手动刷新", "自动刷新"])
    refresh_col1, refresh_col2 = st.columns(2)
    with refresh_col1:
        st.number_input("刷新间隔", value=30, min_value=1, max_value=3600)
    with refresh_col2:
        st.selectbox("间隔单位", ["秒", "分钟"])
    st.markdown("</div>", unsafe_allow_html=True)
    
    if st.button("保存系统设置", use_container_width=True):
        st.success("系统设置已保存！")
