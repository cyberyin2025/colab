import streamlit as st
from .monitor_pool import show_jiangkongchi
from .realtime_score import show_shishipingfen
from .signal_alert import show_xinhaotixing
from .stock_detail import show_biaodixiangqing

def show_panzhong_submodule(submodule):
    if submodule == "监控池管理":
        show_jiangkongchi()
    elif submodule == "实时评分":
        show_shishipingfen()
    elif submodule == "信号提醒":
        show_xinhaotixing()
    elif submodule == "标的详情":
        show_biaodixiangqing()
