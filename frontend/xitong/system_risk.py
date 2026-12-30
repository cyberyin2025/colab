import streamlit as st


def show():
    st.header("⚙️ 系统管理 - 风险管理")
    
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
    st.markdown("#### 资金配置")
    st.number_input("账户总金额", value=1000000.0, step=0.01, format="%.2f")
    st.number_input("可用最大金额", value=800000.0, step=0.01, format="%.2f")
    st.markdown("</div>", unsafe_allow_html=True)
    
    st.markdown('<div class="section-box">', unsafe_allow_html=True)
    st.markdown("#### 持仓数量控制")
    st.number_input("最多持仓股票数", value=10, min_value=1, max_value=100)
    st.number_input("最少持仓股票数", value=3, min_value=0, max_value=50)
    st.markdown("</div>", unsafe_allow_html=True)
    
    st.markdown('<div class="section-box">', unsafe_allow_html=True)
    st.markdown("#### 止损设置")
    st.selectbox("止损模式", ["单笔止损", "分级止损"])
    st.number_input("止损幅度 (%)", value=5.0, min_value=0.0, max_value=50.0, step=0.1)
    st.markdown("</div>", unsafe_allow_html=True)
    
    st.markdown('<div class="section-box">', unsafe_allow_html=True)
    st.markdown("#### 止盈设置")
    st.selectbox("止盈模式", ["单笔止盈", "分级止盈"])
    st.markdown("</div>", unsafe_allow_html=True)
    
    st.markdown('<div class="section-box">', unsafe_allow_html=True)
    st.markdown("#### 操作模式")
    st.selectbox("操作模式", ["手动确认", "自动执行"])
    st.markdown("</div>", unsafe_allow_html=True)
    
    if st.button("保存风险管理配置", use_container_width=True):
        st.success("风险管理配置已保存！")
