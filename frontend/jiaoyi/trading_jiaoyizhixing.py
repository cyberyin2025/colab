import streamlit as st


def show():
    st.header("💹 量化交易 - 交易执行")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 下单面板")
        code = st.text_input("标的代码")
        price = st.number_input("价格", value=0.0)
        amount = st.number_input("数量", value=0)
        order_type = st.selectbox("类型", ["限价", "市价"])
        
        st.button("买入", type="primary")
        st.button("卖出")
        
        st.markdown("---")
        st.markdown("#### 条件单")
        st.checkbox("价格触发")
        st.checkbox("指标触发")
        st.button("设置条件单")
    
    with col2:
        st.markdown("### 委托列表")
        st.info("表格占位：待成交 / 已成交 / 已撤单")
        st.button("撤单")
        st.button("查单")
