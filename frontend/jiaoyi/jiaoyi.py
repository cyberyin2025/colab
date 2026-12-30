import streamlit as st
from .trading_gupiaochi import show as show_gupiaochi
from .trading_chicang import show as show_chicang
from .trading_jiaoyirizhi import show as show_jiaoyirizhi

def show_jiaoyi_submodule(submodule):
    if submodule == "股票池":
        show_gupiaochi()
    elif submodule == "持仓管理":
        show_chicang()
    elif submodule == "交易日志":
        show_jiaoyirizhi()
