import streamlit as st

try:
    from .test_indicators import show as show_indicators
    TEST_INDICATORS_AVAILABLE = True
except ImportError:
    TEST_INDICATORS_AVAILABLE = False

try:
    from .test_finplot import show as show_finplot
    TEST_FINPLOT_AVAILABLE = True
except ImportError:
    TEST_FINPLOT_AVAILABLE = False

def show_ceshi_submodule(submodule):
    if submodule == "主副图指标测试":
        if TEST_INDICATORS_AVAILABLE:
            show_indicators()
        else:
            st.warning("⚠️ 主副图指标测试模块暂不可用")
            st.info("提示：该功能需要 test_indicators.py 文件")
    elif submodule == "K线图测试（多库）":
        if TEST_FINPLOT_AVAILABLE:
            show_finplot()
        else:
            st.warning("⚠️ K线图测试模块暂不可用")
            st.info("提示：该功能需要 test_finplot.py 文件")
