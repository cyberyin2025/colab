import streamlit as st

def show_yonghu_quanxian():
    st.header("⚙️ 系统管理 - 用户和权限")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 操作")
        st.button("新增用户", type="primary")
        st.button("编辑用户")
        st.button("删除用户")
        
        st.markdown("---")
        st.markdown("### 角色")
        role = st.radio("角色", ["管理员", "交易员", "观察员"], label_visibility="collapsed")
    
    with col2:
        st.markdown("### 用户列表")
        st.info("表格占位：用户名 / 角色 / 状态 / 最后登录 / 操作")
        
        st.markdown("---")
        st.markdown("### 权限列表")
        st.checkbox("盘后分析", value=True)
        st.checkbox("盘中监控", value=True)
        st.checkbox("交易执行", value=True)
        st.checkbox("持仓管理", value=True)
        st.checkbox("系统配置", value=False)
        st.checkbox("用户管理", value=False)
        
        st.button("保存权限", type="primary")
