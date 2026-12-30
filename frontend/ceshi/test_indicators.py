import streamlit as st
import sys
import os
import pandas as pd

os.environ['PYTHONIOENCODING'] = 'utf-8'

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(current_dir)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from shared.tdxdata.db_config import get_db_path
import duckdb

try:
    from legacy.frontend.kline_echart import plot_kline
    KLINE_ECHART_AVAILABLE = True
except ImportError:
    KLINE_ECHART_AVAILABLE = False

from legacy.frontend.kline_config_manager import KlineConfigManager

PERIOD_OPTIONS = {
    0: "1分钟",
    1: "5分钟",
    2: "15分钟",
    3: "30分钟",
    4: "60分钟",
    5: "日线"
}

PERIOD_TABLE_MAP = {
    0: "kline_1min",
    1: "kline_5min",
    2: "kline_5min",
    3: "kline_5min",
    4: "kline_5min",
    5: "kline_daily"
}

PERIOD_AGG_MAP = {
    0: 1,
    1: 1,
    2: 3,
    3: 6,
    4: 12,
    5: 0
}


def complete_stock_code(code: str) -> str:
    """自动补全股票代码前缀"""
    code = code.strip().lower()
    
    if len(code) == 6 and code.isdigit():
        if code.startswith('6'):
            return f'sh{code}'
        elif code.startswith('0') or code.startswith('3'):
            return f'sz{code}'
        elif code.startswith('8') or code.startswith('9'):
            return f'bj{code}'
    
    return code


def load_from_table(code: str, table_name: str, units: int = 500):
    """从指定表加载数据"""
    try:
        db_path = get_db_path()
        conn = duckdb.connect(db_path)
        
        date_col = 'trade_date'
        
        limit = units * 50 if 'min' in table_name else units * 20
        
        if 'min' in table_name:
            query = f"""
                SELECT {date_col} as date, minute_time, open, high, low, close, volume, amount
                FROM {table_name}
                WHERE code = '{code}'
                ORDER BY minute_time DESC
                LIMIT {limit}
            """
            df = conn.execute(query).fetchdf()
            df = df.sort_values("minute_time").reset_index(drop=True)
        else:
            query = f"""
                SELECT {date_col} as date, open, high, low, close, volume, amount
                FROM {table_name}
                WHERE code = '{code}'
                ORDER BY {date_col} DESC
                LIMIT {limit}
            """
            df = conn.execute(query).fetchdf()
            df = df.sort_values("date").reset_index(drop=True)
            df['minute_time'] = pd.to_datetime(df['date'])
        
        conn.close()
        
        if len(df) == 0:
            return None
        
        return df
        
    except Exception as e:
        st.error(f"从 {table_name} 加载数据失败: {e}")
        return None


def aggregate_kline(df: pd.DataFrame, agg_count: int) -> pd.DataFrame:
    """聚合K线数据"""
    if agg_count <= 1 or len(df) == 0:
        return df
    
    df = df.copy().reset_index(drop=True)
    result = []
    
    for i in range(0, len(df), agg_count):
        chunk = df.iloc[i:i + agg_count]
        if len(chunk) == 0:
            continue
        
        result.append({
            'date': chunk.iloc[-1]['date'],
            'minute_time': chunk.iloc[-1]['minute_time'],
            'open': chunk.iloc[0]['open'],
            'high': chunk['high'].max(),
            'low': chunk['low'].min(),
            'close': chunk.iloc[-1]['close'],
            'volume': chunk['volume'].sum(),
            'amount': chunk['amount'].sum()
        })
    
    return pd.DataFrame(result)


def load_data(code: str, period: int, units: int = 500):
    """加载数据"""
    code = complete_stock_code(code)
    
    table_name = PERIOD_TABLE_MAP[period]
    agg_count = PERIOD_AGG_MAP[period]
    
    df = load_from_table(code, table_name, units)
    
    if df is None:
        return None
    
    if agg_count > 1:
        df = aggregate_kline(df, agg_count)
        df = df.tail(units).reset_index(drop=True)
    elif agg_count == 1 and len(df) > units:
        df = df.tail(units).reset_index(drop=True)
    
    df['datetime'] = df['minute_time']
    
    return df


def show_indicator_manager(config_manager):
    """显示指标管理区域"""
    st.subheader("📋 指标管理")
    
    all_indicators = config_manager.get_all_available_indicators()
    
    if "indicator_changes" not in st.session_state:
        st.session_state.indicator_changes = {}
    
    main_indicators = [ind for ind in all_indicators if ind.type == 'main']
    sub_indicators = [ind for ind in all_indicators if ind.type == 'sub']
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**主图指标**")
        for ind in main_indicators:
            key = f"ind_{ind.code}_enabled"
            current_value = st.session_state.indicator_changes.get(ind.code, ind.enabled)
            checked = st.checkbox(
                f"{ind.name} ({ind.code})",
                value=current_value,
                key=key
            )
            if checked != current_value:
                st.session_state.indicator_changes[ind.code] = checked
    
    with col2:
        st.write("**副图指标**")
        for ind in sub_indicators:
            key = f"ind_{ind.code}_enabled"
            current_value = st.session_state.indicator_changes.get(ind.code, ind.enabled)
            checked = st.checkbox(
                f"{ind.name} ({ind.code})",
                value=current_value,
                key=key
            )
            if checked != current_value:
                st.session_state.indicator_changes[ind.code] = checked
    
    st.write("---")
    
    col_save, _ = st.columns([1, 3])
    with col_save:
        if st.button("💾 保存指标配置", type="primary", width="stretch"):
            for code, enabled in st.session_state.indicator_changes.items():
                config_manager.update_indicator_enabled(code, enabled)
            st.session_state.indicator_changes = {}
            st.success("✅ 指标配置已保存！")
            st.rerun()
    
    st.write("---")
    
    st.write("**配置文件位置**:")
    st.code(config_manager.zbdsp_file)
    
    st.info("""
    提示：
    - 修改指标后请点击保存按钮
    - 启用/禁用指标会立即反映在配置选项中
    """)


def show_config_section(config_manager, chart_id="trading"):
    """显示配置区域"""
    full_config = config_manager.get_config()
    chart_config = full_config.charts.get(chart_id)
    
    if not chart_config:
        return
    
    if "show_indicator_manager" not in st.session_state:
        st.session_state.show_indicator_manager = False
    
    col_mgr, _ = st.columns([1, 3])
    with col_mgr:
        if st.button(
            "📋 指标管理" if not st.session_state.show_indicator_manager else "📋 隐藏指标管理",
            type="secondary",
            width="stretch"
        ):
            st.session_state.show_indicator_manager = not st.session_state.show_indicator_manager
            st.rerun()
    
    if st.session_state.show_indicator_manager:
        st.divider()
        show_indicator_manager(config_manager)
        st.divider()
    
    st.subheader("⚙️ 指标配置")
    
    available_main_inds = config_manager.get_available_main_indicators()
    main_ind_options = {ind.code: ind.name for ind in available_main_inds}
    
    current_main_inds = set(chart_config.main_chart.indicators)
    new_main_inds = []
    
    cols = st.columns(4)
    for i, ind in enumerate(available_main_inds):
        with cols[i % 4]:
            checked = st.checkbox(
                main_ind_options[ind.code],
                value=ind.code in current_main_inds,
                key=f"cfg_main_{chart_id}_{ind.code}"
            )
            if checked:
                new_main_inds.append(ind.code)
    
    st.write("---")
    
    st.subheader(f"📊 副图配置（当前 {len(chart_config.sub_charts)} 个）")
    
    available_sub_inds = config_manager.get_available_sub_indicators()
    sub_ind_options = {ind.code: ind.name for ind in available_sub_inds}
    
    for idx, sub_chart in enumerate(chart_config.sub_charts):
        with st.container():
            st.markdown("""
                <div style="background: #f8f9fa; padding: 10px; border-radius: 8px; margin-bottom: 10px;">
            """, unsafe_allow_html=True)
            
            col_a, col_b, col_c, col_d = st.columns([1, 2, 1, 1])
            
            with col_a:
                st.markdown(f"**副图 {idx + 1}**")
            
            with col_b:
                current_sub_idx = [ind.code for ind in available_sub_inds].index(sub_chart.indicator) if sub_chart.indicator in [ind.code for ind in available_sub_inds] else 0
                new_indicator = st.selectbox(
                    "指标",
                    options=[ind.code for ind in available_sub_inds],
                    format_func=lambda c: sub_ind_options[c],
                    index=current_sub_idx,
                    key=f"cfg_sub_ind_{chart_id}_{sub_chart.id}"
                )
            
            with col_c:
                if idx > 0:
                    if st.button("⬆️ 上移", key=f"cfg_up_{chart_id}_{sub_chart.id}"):
                        config_manager.move_sub_chart_up(chart_id, sub_chart.id)
                        st.rerun()
            
            with col_d:
                if st.button("🗑️ 删除", key=f"cfg_del_{chart_id}_{sub_chart.id}"):
                    config_manager.remove_sub_chart(chart_id, sub_chart.id)
                    st.rerun()
            
            st.markdown("</div>", unsafe_allow_html=True)
    
    st.write("---")
    
    if len(chart_config.sub_charts) < 5:
        col_add1, col_add2 = st.columns([2, 1])
        
        with col_add1:
            new_sub_ind = st.selectbox(
                "选择指标",
                options=[ind.code for ind in available_sub_inds],
                format_func=lambda c: sub_ind_options[c],
                key="cfg_new_sub_ind"
            )
        
        with col_add2:
            if st.button("➕ 添加副图", type="primary"):
                config_manager.add_sub_chart(chart_id, sub_ind_options[new_sub_ind], new_sub_ind)
                st.rerun()
    
    st.write("---")
    
    st.subheader("📐 图表高度设置")
    
    col_h1, col_h2 = st.columns([1, 1])
    with col_h1:
        new_base_height = st.number_input(
            "基础高度 (px)",
            min_value=300,
            max_value=1500,
            value=getattr(chart_config, 'base_height', 500),
            step=50,
            key=f"cfg_base_height_{chart_id}"
        )
    with col_h2:
        new_sub_height_per = st.number_input(
            "副图高度 (px/个)",
            min_value=100,
            max_value=500,
            value=getattr(chart_config, 'sub_height_per', 180),
            step=20,
            key=f"cfg_sub_height_{chart_id}"
        )
    
    st.write("---")
    
    col_save, col_reset = st.columns([1, 1])
    
    with col_save:
        if st.button("💾 保存配置", type="primary", width="stretch"):
            if new_main_inds != current_main_inds:
                chart_config.main_chart.indicators = new_main_inds
            
            for sub_chart in chart_config.sub_charts:
                key_ind = f"cfg_sub_ind_{chart_id}_{sub_chart.id}"
                if key_ind in st.session_state:
                    sub_chart.indicator = st.session_state[key_ind]
            
            chart_config.base_height = new_base_height
            chart_config.sub_height_per = new_sub_height_per
            
            config_manager.save_chart_config(chart_id, chart_config)
            st.success("✅ 配置已保存！")
    
    with col_reset:
        if st.button("🔄 重置为默认", type="secondary", width="stretch"):
            config_manager.reset_to_default()
            st.success("✅ 已重置为默认配置！")
            st.rerun()


def show():
    """显示主副图指标测试界面"""
    st.markdown("""
        <style>
        .card {
            background: white;
            border-radius: 10px;
            padding: 20px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.08);
            margin-bottom: 20px;
        }
        .panel-header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 12px 16px;
            border-radius: 8px 8px 0 0;
            margin: -20px -20px 20px -20px;
        }
        .panel-header h3 {
            margin: 0;
            font-size: 15px;
            font-weight: 600;
        }
        </style>
    """, unsafe_allow_html=True)
    
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("""
        <div class="panel-header">
            <h3>📊 主副图指标测试</h3>
        </div>
    """, unsafe_allow_html=True)
    
    st.info("💡 这里的配置同时用于量化交易系统的 K 线图显示")
    
    if not KLINE_ECHART_AVAILABLE:
        st.error("K线图模块不可用，请检查 kline_echart.py 文件")
        st.markdown('</div>', unsafe_allow_html=True)
        return
    
    config_manager = KlineConfigManager()
    
    if "show_config" not in st.session_state:
        st.session_state.show_config = False
    
    col_toggle, _ = st.columns([1, 3])
    with col_toggle:
        if st.button(
            "⚙️ 显示/隐藏配置" if not st.session_state.show_config else "📉 隐藏配置",
            type="secondary",
            width="stretch"
        ):
            st.session_state.show_config = not st.session_state.show_config
            st.rerun()
    
    if st.session_state.show_config:
        st.divider()
        show_config_section(config_manager, "trading")
    
    st.divider()
    
    st.subheader("📈 K线图参数")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        stock_code = st.text_input("股票代码", value="300842", max_chars=6)
    
    with col2:
        period_option = st.selectbox(
            "选择周期",
            options=list(PERIOD_OPTIONS.values()),
            index=5
        )
    
    period_code = [k for k, v in PERIOD_OPTIONS.items() if v == period_option][0]
    
    if st.button("绘制K线图", type="primary", width="stretch"):
        if not stock_code or len(stock_code) != 6 or not stock_code.isdigit():
            st.error("请输入6位数字的股票代码")
        else:
            with st.spinner("正在加载数据并绘制图表..."):
                df = load_data(stock_code, period_code, units=500)
                
                if df is not None and len(df) > 0:
                    st.success(f"成功加载 {len(df)} 条数据")
                    
                    chart_config = config_manager.get_chart_config("trading")
                    plot_kline(df, stock_code, period_option, period_code, chart_config)
                    
                    with st.expander("查看数据详情"):
                        st.dataframe(df.tail(50), width="stretch")
                else:
                    st.error(f"未找到 {stock_code} 的{period_option}数据")
    
    st.divider()
    
    st.markdown("### 使用说明")
    st.info("""
        - **显示/隐藏配置**：点击顶部按钮可以显示或隐藏指标配置
        - **股票代码**：输入6位数字的股票代码（如300842）
        - **选择周期**：支持日线、5分钟、15分钟、30分钟、60分钟
        - **指标说明**：
          - 主图：K线 + 您配置的均线
          - 副图：您配置的副图指标
        - **交互功能**：支持滚轮缩放、拖拽平移
        - **注意**：这里的配置同时也会用于量化交易系统的 K 线图显示
    """)
    
    st.divider()
    
    st.markdown('</div>', unsafe_allow_html=True)
