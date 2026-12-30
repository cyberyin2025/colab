import streamlit as st
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(os.path.dirname(current_dir))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

def show_settings():
    st.header("⚙️ 系统管理 - 系统配置")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 配置分类")
        config_type = st.radio("配置", ["账户刷新设置", "数据源", "通知配置"], label_visibility="collapsed")
    
    with col2:
        st.markdown("### 配置项")
        if config_type == "账户刷新设置":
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
        elif config_type == "数据源":
            st.selectbox("主数据源", ["通达信", "AKShare", "BaoStock"])
            st.text_input("数据路径")
        elif config_type == "通知配置":
            st.checkbox("启用微信通知")
            st.text_input("WebHook URL")
        
        st.button("保存配置", type="primary")
