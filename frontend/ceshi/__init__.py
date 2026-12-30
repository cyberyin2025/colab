"""
测试界面模块
"""
from .ceshi import show_ceshi_submodule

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

__all__ = [
    'show_ceshi_submodule',
    'show_indicators',
    'show_finplot',
    'TEST_INDICATORS_AVAILABLE',
    'TEST_FINPLOT_AVAILABLE'
]
