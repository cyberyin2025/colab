import streamlit as st
from .system_broker import show as show_broker
from .system_risk import show as show_risk
from .settings import show_settings as show_peizhi
from .user_permission import show_yonghu_quanxian
from .log import show_rizhi

def show_xitong_submodule(submodule):
    if submodule == "券商接口":
        show_broker()
    elif submodule == "风险管理":
        show_risk()
    elif submodule == "系统配置":
        show_peizhi()
    elif submodule == "用户和权限":
        show_yonghu_quanxian()
    elif submodule == "日志查看":
        show_rizhi()
