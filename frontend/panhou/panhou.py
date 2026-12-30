import streamlit as st
from .base_pool import show_jichuchi
from .multi_factor import show_duoyinzi
from .concept_index import show_concept_index
from .indicator_calc import show_indicator_calc

def show_panhou_submodule(submodule):
    if submodule == "概念指数分析":
        show_concept_index()
    elif submodule == "多因子选股":
        show_duoyinzi()
    elif submodule == "基本面选股":
        show_jichuchi()
    elif submodule == "指标计算":
        show_indicator_calc()
