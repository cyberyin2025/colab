#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
===============================================================================
量化交易系统 - 主界面入口
===============================================================================

文件说明：
    这是量化交易系统的主界面程序，基于 Streamlit 框架构建，
    提供完整的量化交易系统功能模块。

主要功能模块：
    ┌───────────────────────────────────────────────────────────────────────┐
    │ 1. 📊 盘后分析模块                                                  │
    │    ├── 基础池管理 - 管理股票基础池，筛选候选股票                   │
    │    ├── 多因子选股 - 基于多因子模型进行股票筛选                     │
    │    ├── 选股结果 - 查看和分析选股结果                               │
    │    └── 回测分析 - 策略回测和性能分析                               │
    ├───────────────────────────────────────────────────────────────────────┤
    │ 2. 📈 盘中监控模块                                                  │
    │    ├── 监控池管理 - 管理实时监控股票池                             │
    │    ├── 实时评分 - 股票实时评分和排名                               │
    │    ├── 信号提醒 - 买卖信号实时提醒                                 │
    │    └── 标的详情 - 查看单只股票详细信息                             │
    ├───────────────────────────────────────────────────────────────────────┤
    │ 3. 💹 量化交易模块                                                  │
    │    ├── 股票池 - 管理交易股票池                                     │
    │    ├── 持仓管理 - 查看和管理当前持仓                               │
    │    └── 交易日志 - 查看历史交易记录                                 │
    ├───────────────────────────────────────────────────────────────────────┤
    │ 4. ⚙️ 系统管理模块                                                  │
    │    ├── 券商接口 - 配置和管理券商交易接口                           │
    │    ├── 风险管理 - 设置风险控制参数                                 │
    │    ├── 系统配置 - 系统参数配置                                     │
    │    ├── 用户和权限 - 用户管理和权限设置                             │
    │    └── 日志查看 - 查看系统运行日志                                 │
    ├───────────────────────────────────────────────────────────────────────┤
    │ 5. 🧪 测试界面模块                                                  │
    │    ├── 主副图指标测试 - 测试技术指标显示                           │
    │    └── K线图测试（多库） - 测试多数据源K线图                       │
    └───────────────────────────────────────────────────────────────────────┘

技术特点：
    - 基于 Streamlit 框架，无需前端开发
    - 响应式布局，支持宽屏显示
    - 侧边栏导航，方便模块切换
    - 深色主题，护眼设计
    - 实时交互，数据即时更新

启动方式：
    方式一：使用批处理脚本（推荐）
        双击：启动前端界面.bat
    
    方式二：使用 Python 脚本
        运行：python start_frontend.py
    
    方式三：直接使用 streamlit 命令
        运行：streamlit run src/frontend/main.py

访问地址：
    本地访问：http://localhost:8501
    局域网访问：http://[你的IP地址]:8501

关闭方式：
    在运行 Streamlit 的终端窗口中按 Ctrl+C
    或者直接关闭该终端窗口

作者：量化交易系统开发团队
日期：2026-02-22
版本：1.0.0
===============================================================================
"""

import streamlit as st
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(current_dir)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from legacy.frontend.panhou import show_panhou_submodule, show_jichuchi, show_duoyinzi, show_concept_index, show_indicator_calc
from legacy.frontend.panzhong import show_panzhong_submodule
from legacy.frontend.jiaoyi import show_jiaoyi_submodule
from legacy.frontend.xitong import show_xitong_submodule, show_broker, show_risk, show_settings, show_yonghu_quanxian, show_rizhi, show_llm_settings
from legacy.frontend.ceshi import show_ceshi_submodule

st.set_page_config(
    page_title="量化交易系统",
    page_icon="📊",
    layout="wide"
)

st.markdown("""
    <style>
    .main-content {
        margin-top: 0;
    }
    </style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.title("📊 量化交易系统")
    st.markdown("---")

    main_module = st.radio(
        "选择模块",
        ["📊 盘后分析", "📈 盘中监控", "💹 量化交易", "⚙️ 系统管理", "🧪 测试界面"],
        index=0
    )

    st.markdown("---")

    submodule = None
    if main_module == "📊 盘后分析":
        st.markdown("### 📊 盘后分析")
        submodule = st.radio(
            "选择子模块",
            ["概念指数分析", "多因子选股", "指标计算", "基本面选股"],
            index=0,
            label_visibility="collapsed",
            key="panhou_sub"
        )
    elif main_module == "📈 盘中监控":
        st.markdown("### 📈 盘中监控")
        submodule = st.radio(
            "选择子模块",
            ["监控池管理", "实时评分", "信号提醒", "标的详情"],
            index=0,
            label_visibility="collapsed",
            key="panzhong_sub"
        )
    elif main_module == "💹 量化交易":
        st.markdown("### 💹 量化交易")
        submodule = st.radio(
            "选择子模块",
            ["股票池", "持仓管理", "交易日志"],
            index=0,
            label_visibility="collapsed",
            key="jiaoyi_sub"
        )
    elif main_module == "⚙️ 系统管理":
        st.markdown("### ⚙️ 系统管理")
        submodule = st.radio(
            "选择子模块",
            ["券商接口", "风险管理", "系统配置", "用户和权限", "日志查看", "大模型设置"],
            index=0,
            label_visibility="collapsed",
            key="xitong_sub"
        )
    elif main_module == "🧪 测试界面":
        st.markdown("### 🧪 测试界面")
        submodule = st.radio(
            "选择子模块",
            ["主副图指标测试", "K线图测试（多库）"],
            index=0,
            label_visibility="collapsed",
            key="ceshi_sub"
        )

st.markdown('<div class="main-content">', unsafe_allow_html=True)

if main_module == "📊 盘后分析" and submodule:
    if submodule == "概念指数分析":
        show_concept_index()
    elif submodule == "多因子选股":
        show_duoyinzi()
    elif submodule == "基本面选股":
        show_jichuchi()
    elif submodule == "指标计算":
        show_indicator_calc()
elif main_module == "📈 盘中监控" and submodule:
    show_panzhong_submodule(submodule)
elif main_module == "💹 量化交易" and submodule:
    show_jiaoyi_submodule(submodule)
elif main_module == "⚙️ 系统管理" and submodule:
    if submodule == "券商接口":
        show_broker()
    elif submodule == "风险管理":
        show_risk()
    elif submodule == "系统配置":
        show_settings()
    elif submodule == "用户和权限":
        show_yonghu_quanxian()
    elif submodule == "日志查看":
        show_rizhi()
    elif submodule == "大模型设置":
        show_llm_settings()
elif main_module == "🧪 测试界面" and submodule:
    show_ceshi_submodule(submodule)

st.markdown('</div>', unsafe_allow_html=True)
