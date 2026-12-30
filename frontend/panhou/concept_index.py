import streamlit as st
import sys
import os
import pandas as pd
from io import StringIO
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(os.path.dirname(current_dir))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from .concept_service import ConceptIndexService
from .filter_persistence import FilterPersistence
from shared.llm import LLMConfig, LLMManager
from shared.tdxdata.blk.getblk_stock import read_blocknew_cfg, find_best_match, read_blk_file, write_blk_file


def format_change_color(val):
    """根据涨跌幅返回颜色"""
    if pd.isna(val):
        return ""
    if val > 0:
        return f"color: red; font-weight: bold"
    elif val < 0:
        return f"color: green; font-weight: bold"
    else:
        return ""


def validate_and_fix_lower_bound(value, min_val):
    """验证并修正下限值（不低于min_val）"""
    if value < min_val:
        return min_val
    return value


def validate_and_fix_upper_bound(value, max_val):
    """验证并修正上限值（不高于max_val）"""
    if value > max_val:
        return max_val
    return value


def format_criteria_display(criteria, filter_date=None):
    """格式化筛选条件显示"""
    parts = []
    if filter_date:
        parts.append(f"{filter_date}")
    if 'min_change' in criteria or 'max_change' in criteria:
        min_c = criteria.get('min_change', 0)
        max_c = criteria.get('max_change', 20)
        parts.append(f"涨幅 {min_c} 到 {max_c}%")
    if 'min_volume_ratio' in criteria or 'max_volume_ratio' in criteria:
        min_v = criteria.get('min_volume_ratio', 1.0)
        max_v = criteria.get('max_volume_ratio', 10.0)
        parts.append(f"量比 {min_v} 到 {max_v}")
    if 'min_concept_amount' in criteria:
        parts.append(f"指数成交额≥{criteria['min_concept_amount']}亿")
    if 'min_stock_amount' in criteria:
        parts.append(f"个股成交额≥{criteria['min_stock_amount']}亿")
    return "，".join(parts)


def show_concept_index():
    st.markdown("""
        <style>
            h1 {font-size: 1.5rem !important;}
            h2 {font-size: 1.2rem !important;}
            h3 {font-size: 1rem !important;}
            .stMarkdown h3 {font-size: 1rem !important;}
            .small-label {font-size: 0.875rem !important;}
            .main {padding-top: 0rem !important;}
            .block-container {padding-top: 1rem !important;}
        </style>
    """, unsafe_allow_html=True)
    
    st.header("📊 盘后分析 - 概念指数分析")
    
    concept_service = ConceptIndexService()
    filter_persistence = FilterPersistence()
    llm_config = LLMConfig()
    llm_manager = LLMManager()
    
    # 获取最新交易日
    latest_trade_date = concept_service.get_latest_trade_date()
    if not latest_trade_date:
        latest_trade_date = datetime.now().date()
    
    # 定义临时文件路径
    current_file_dir = os.path.dirname(os.path.abspath(__file__))
    workfile_dir = os.path.join(current_file_dir, "workfile")
    # 如果workfile目录不存在，则创建
    if not os.path.exists(workfile_dir):
        os.makedirs(workfile_dir)
    temp_file_path = os.path.join(workfile_dir, "temp_concept_list.csv")
    
    # 检查是否有临时文件
    has_temp_file = os.path.exists(temp_file_path)
    
    # 加载临时文件（如果存在且没有重置）
    if has_temp_file and 'temp_loaded' not in st.session_state:
        try:
            df_temp = pd.read_csv(temp_file_path, encoding='utf-8-sig')
            st.session_state['filtered_concepts'] = df_temp
            st.session_state['temp_loaded'] = True
        except Exception as e:
            print(f"加载临时文件失败: {e}")
    
    # 加载筛选方案（如果存在且没有加载过）
    import json
    concept_filter_path = os.path.join(workfile_dir, "concept_index_filter.json")
    if os.path.exists(concept_filter_path) and 'filter_loaded' not in st.session_state:
        try:
            with open(concept_filter_path, 'r', encoding='utf-8') as f:
                filter_data = json.load(f)
                
            if 'min_change' in filter_data:
                st.session_state['min_change'] = filter_data['min_change']
            if 'max_change' in filter_data:
                st.session_state['max_change'] = filter_data['max_change']
            if 'min_vr' in filter_data:
                st.session_state['min_vr'] = filter_data['min_vr']
            if 'max_vr' in filter_data:
                st.session_state['max_vr'] = filter_data['max_vr']
            if 'min_concept_amount' in filter_data:
                st.session_state['min_concept_amount'] = filter_data['min_concept_amount']
            if 'min_stock_amount' in filter_data:
                st.session_state['min_stock_amount'] = filter_data['min_stock_amount']
            
            st.session_state['filter_loaded'] = True
        except Exception as e:
            print(f"加载筛选方案失败: {e}")
    
    # 加载成分股筛选方案（如果存在且没有加载过）
    stock_filter_path = os.path.join(workfile_dir, "concept_stock_filter.json")
    if os.path.exists(stock_filter_path) and 'stock_filter_loaded' not in st.session_state:
        try:
            with open(stock_filter_path, 'r', encoding='utf-8') as f:
                filter_data = json.load(f)
                
            if 'comp_min_change' in filter_data:
                st.session_state['comp_min_change'] = filter_data['comp_min_change']
            if 'comp_max_change' in filter_data:
                st.session_state['comp_max_change'] = filter_data['comp_max_change']
            if 'comp_min_vr' in filter_data:
                st.session_state['comp_min_vr'] = filter_data['comp_min_vr']
            if 'comp_min_amount' in filter_data:
                st.session_state['comp_min_amount'] = filter_data['comp_min_amount']
            if 'sort_type_index' in filter_data:
                st.session_state['sort_type_index'] = filter_data['sort_type_index']
            if 'n_value' in filter_data:
                st.session_state['n_value'] = filter_data['n_value']
            if 'use_avg_amount_filter' in filter_data:
                st.session_state['use_avg_amount_filter'] = filter_data['use_avg_amount_filter']
            
            st.session_state['stock_filter_loaded'] = True
        except Exception as e:
            print(f"加载成分股筛选方案失败: {e}")
    
    # 筛选条件区域 - 第一行：日期、涨幅、量比、指数成交额、个股成交额
    col1, col2, col3, col4, col5 = st.columns([1, 1, 1, 1, 1])
    
    with col1:
        selected_date = st.date_input("筛选日期", value=latest_trade_date, key="filter_date")
    
    with col2:
        st.markdown('<p class="small-label">涨幅范围（%）</p>', unsafe_allow_html=True)
        col_change1, col_change2 = st.columns(2)
        with col_change1:
            min_change = st.number_input("下限", 
                                        value=st.session_state.get('min_change', 0.0),
                                        step=0.1,
                                        key="min_change_input")
            min_change = validate_and_fix_lower_bound(min_change, -20.0)
        with col_change2:
            max_change = st.number_input("上限", 
                                        value=st.session_state.get('max_change', 20.0),
                                        step=0.1,
                                        key="max_change_input")
            max_change = validate_and_fix_upper_bound(max_change, 20.0)
        st.session_state['min_change'] = min_change
        st.session_state['max_change'] = max_change
    
    with col3:
        st.markdown('<p class="small-label">量比范围</p>', unsafe_allow_html=True)
        col_vr1, col_vr2 = st.columns(2)
        with col_vr1:
            min_vr = st.number_input("下限", 
                                     value=st.session_state.get('min_vr', 1.0),
                                     step=0.1,
                                     key="min_vr_input")
            min_vr = validate_and_fix_lower_bound(min_vr, 0.1)
        with col_vr2:
            max_vr = st.number_input("上限", 
                                     value=st.session_state.get('max_vr', 10.0),
                                     step=0.1,
                                     key="max_vr_input")
            max_vr = validate_and_fix_upper_bound(max_vr, 100.0)
        st.session_state['min_vr'] = min_vr
        st.session_state['max_vr'] = max_vr
    
    with col4:
        st.markdown('<p class="small-label">指数最低成交额（亿）</p>', unsafe_allow_html=True)
        min_concept_amount = st.number_input("指数最低成交额", 
                                            min_value=0, 
                                            value=st.session_state.get('min_concept_amount', 100),
                                            step=100,
                                            key="concept_amount_input")
        st.session_state['min_concept_amount'] = min_concept_amount
    
    with col5:
        st.markdown('<p class="small-label">个股最低成交额（亿）</p>', unsafe_allow_html=True)
        min_stock_amount = st.number_input("个股最低成交额", 
                                          min_value=0, 
                                          value=st.session_state.get('min_stock_amount', 10),
                                          step=10,
                                          key="stock_amount_input")
        st.session_state['min_stock_amount'] = min_stock_amount
    
    st.divider()
    
    # 操作按钮区域
    st.markdown("### 操作")
    col_btn1, col_btn2, col_btn3, col_btn4 = st.columns([1, 1, 1, 1])
    
    with col_btn1:
        if st.button("🔍 开始筛选", type="primary", key="start_analyze_btn"):
            with st.spinner("正在分析概念指数..."):
                df_concepts = concept_service.get_concept_indices()
                if len(df_concepts) == 0:
                    st.warning("未找到概念指数数据")
                else:
                    criteria = {
                        'min_change': min_change,
                        'max_change': max_change,
                        'min_volume_ratio': min_vr,
                        'min_amount': min_concept_amount * 100000000
                    }
                    df_filtered = concept_service.filter_concepts(df_concepts, criteria)
                    st.session_state['filtered_concepts'] = df_filtered
                    st.session_state['current_criteria'] = {
                        'min_change': min_change,
                        'max_change': max_change,
                        'min_volume_ratio': min_vr,
                        'max_volume_ratio': max_vr,
                        'min_concept_amount': min_concept_amount,
                        'min_stock_amount': min_stock_amount
                    }
                    st.session_state['filter_date_display'] = selected_date
                    st.session_state['temp_loaded'] = False
                    st.success(f"✅ 分析完成，找到 {len(df_filtered)} 个概念指数")
    
    with col_btn2:
        if st.button("💾 保存筛选方案", key="save_filter_btn"):
            concept_filter_data = {
                'filter_date': selected_date.strftime('%Y-%m-%d') if selected_date else None,
                'min_change': min_change,
                'max_change': max_change,
                'min_vr': min_vr,
                'max_vr': max_vr,
                'min_concept_amount': min_concept_amount,
                'min_stock_amount': min_stock_amount
            }
            
            current_file_dir = os.path.dirname(os.path.abspath(__file__))
            workfile_dir = os.path.join(current_file_dir, "workfile")
            
            if not os.path.exists(workfile_dir):
                os.makedirs(workfile_dir)
            
            import json
            concept_filter_path = os.path.join(workfile_dir, "concept_index_filter.json")
            with open(concept_filter_path, 'w', encoding='utf-8') as f:
                json.dump(concept_filter_data, f, ensure_ascii=False, indent=2)
            
            st.success("✅ 概念指数筛选方案已保存")
    
    with col_btn3:
        if st.button("🔄 重置筛选方案", key="reset_filter_btn"):
            current_file_dir = os.path.dirname(os.path.abspath(__file__))
            workfile_dir = os.path.join(current_file_dir, "workfile")
            concept_filter_path = os.path.join(workfile_dir, "concept_index_filter.json")
            stock_filter_path = os.path.join(workfile_dir, "concept_stock_filter.json")
            
            deleted = False
            if os.path.exists(concept_filter_path):
                try:
                    os.remove(concept_filter_path)
                    deleted = True
                except Exception as e:
                    st.error(f"删除概念指数筛选方案失败: {e}")
            
            if os.path.exists(stock_filter_path):
                try:
                    os.remove(stock_filter_path)
                    deleted = True
                except Exception as e:
                    st.error(f"删除成分股筛选方案失败: {e}")
            
            if deleted:
                st.success("✅ 筛选方案已重置")
                st.rerun()
            else:
                st.info("无筛选方案需要重置")
    
    with col_btn4:
        if st.button("💾 保存列表", key="save_temp_btn"):
            if 'filtered_concepts' in st.session_state:
                df_save = st.session_state['filtered_concepts']
                df_save.to_csv(temp_file_path, index=False, encoding='utf-8-sig')
                st.success("✅ 列表已保存")
            else:
                st.warning("请先筛选")
    
    if has_temp_file:
        st.info("📁 列表已保存")
    
    st.divider()
    
    # 自然语言输入区域
    st.markdown("📝 自然语言输入")
    col_nl1, col_nl2 = st.columns([3, 1])
    with col_nl1:
        nl_input = st.text_area("用自然语言描述筛选条件", 
                               placeholder="例如：找出涨幅超过3%、量比大于1.5的强势概念指数...", 
                               height=60,
                               key="nl_input")
    with col_nl2:
        st.markdown('<p class="small-label">&nbsp;</p>', unsafe_allow_html=True)
        if st.button("✨ AI解析", key="ai_parse"):
            if nl_input:
                default_config = llm_config.get_default_config()
                if default_config:
                    llm_manager.config = default_config
                    criteria, error = llm_manager.parse_concept_filter(nl_input)
                    if error:
                        st.error(f"解析失败: {error}")
                    else:
                        st.success("✅ 解析成功！")
                        st.json(criteria)
                        st.session_state['filter_criteria'] = criteria
                        
                        if 'min_change' in criteria:
                            st.session_state['min_change'] = criteria['min_change']
                        if 'max_change' in criteria:
                            st.session_state['max_change'] = criteria['max_change']
                        if 'min_volume_ratio' in criteria:
                            st.session_state['min_vr'] = criteria['min_volume_ratio']
                        if 'max_volume_ratio' in criteria:
                            st.session_state['max_vr'] = criteria['max_volume_ratio']
                        if 'min_amount' in criteria:
                            st.session_state['min_amount'] = criteria['min_amount']
                else:
                    st.warning("请先配置大模型")
    
    # 概念指数列表区域
    st.markdown("### 📊 概念指数列表")
    
    # 显示当前筛选条件
    if 'current_criteria' in st.session_state:
        filter_date = st.session_state.get('filter_date_display', None)
        st.info(f"📋 当前筛选条件：{format_criteria_display(st.session_state['current_criteria'], filter_date)}")
    
    st.info("💡 提示：点击指数名称右侧的「查看」按钮可以查看成分股")
    
    if 'filtered_concepts' in st.session_state:
        df = st.session_state['filtered_concepts']
        if len(df) > 0:
            df_display = df.copy()
            
            if 'zscode' in df_display.columns:
                df_display = df_display.rename(columns={'zscode': '指数代码'})
            if 'zsname' in df_display.columns:
                df_display = df_display.rename(columns={'zsname': '指数名称'})
            if 'change' in df_display.columns:
                df_display = df_display.rename(columns={'change': '涨幅%'})
            if 'volume_ratio' in df_display.columns:
                df_display = df_display.rename(columns={'volume_ratio': '量比'})
            if 'amount' in df_display.columns:
                df_display['成交额(亿)'] = df_display['amount'] / 100000000
            if 'close' in df_display.columns:
                df_display = df_display.rename(columns={'close': '价格'})
            if 'stock_count' in df_display.columns:
                df_display = df_display.rename(columns={'stock_count': '股票数量'})
            if 'avg_amount' in df_display.columns:
                df_display['平均成交额(亿)'] = df_display['avg_amount'] / 100000000
            
            if '涨幅%' in df_display.columns:
                df_display = df_display.sort_values('涨幅%', ascending=False)
            
            # 选择要显示的列
            display_cols = ['指数代码', '指数名称', '涨幅%', '量比', '成交额(亿)', '股票数量', '平均成交额(亿)', '价格']
            df_table = df_display[display_cols].copy()
            
            # 使用st.dataframe显示概念指数列表（和成分股列表一样的方式）
            st.dataframe(
                df_table.style.applymap(
                    lambda x: format_change_color(x) if pd.notna(x) else "", 
                    subset=['涨幅%']
                ).format(
                    precision=2,
                    subset=['涨幅%', '量比', '价格', '平均成交额(亿)']
                ).format(
                    precision=1,
                    subset=['成交额(亿)']
                ).format(
                    precision=0,
                    subset=['股票数量']
                ),
                use_container_width=True,
                hide_index=True
            )
            
            # 添加查看成分股的选择
            st.divider()
            st.markdown("#### 👁️ 查看成分股")
            concept_names = df_display['指数名称'].tolist()
            concept_codes = df_display['指数代码'].tolist()
            concept_options = [f"{name} ({code})" for name, code in zip(concept_names, concept_codes)]
            
            # 记录之前选中的索引
            prev_selected_idx = st.session_state.get('prev_selected_idx', 0)
            
            # 创建选择框
            selected_idx = st.selectbox(
                "选择概念指数", 
                range(len(concept_options)), 
                format_func=lambda i: concept_options[i],
                index=prev_selected_idx if prev_selected_idx < len(concept_options) else 0,
                key="concept_selector"
            )
            
            # 保存当前选中的索引
            st.session_state['prev_selected_idx'] = selected_idx
            
            # 如果选中的索引变化了，或者用户第一次打开，直接显示成分股
            if selected_idx != st.session_state.get('last_shown_idx', -1):
                st.session_state['selected_concept_code'] = concept_codes[selected_idx]
                st.session_state['selected_concept'] = concept_names[selected_idx]
                st.session_state['last_shown_idx'] = selected_idx
            
            st.divider()
            st.markdown("### 📥 导出功能")
            col_export1, col_export2 = st.columns(2)
            
            with col_export1:
                if st.button("📄 导出 CSV", key="export_csv_btn"):
                    csv = df_display.to_csv(index=False, encoding='utf-8-sig')
                    st.download_button(
                        label="⬇️ 下载 CSV",
                        data=csv,
                        file_name=f"concept_indices_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        mime="text/csv"
                    )
            
            with col_export2:
                if st.button("📂 导入通达信板块", key="import_tdx_block_btn"):
                    st.session_state['show_block_import'] = True
        else:
            st.info("没有符合条件的概念指数")
        
        if st.session_state.get('show_block_import', False):
            st.markdown("---")
            st.markdown("### 📂 通达信板块选择")
            
            block_search = st.text_input("输入板块名称搜索", placeholder="输入板块名称...", key="block_search")
            
            try:
                blocks = read_blocknew_cfg()
                
                if block_search:
                    matched = find_best_match(block_search, blocks)
                    if matched:
                        st.success(f"找到匹配板块: {matched['name']}")
                        if st.button(f"选择板块: {matched['name']}", key="select_matched_block"):
                            st.session_state['selected_block'] = matched
                            st.session_state['show_confirm'] = True
                    else:
                        st.warning("未找到匹配板块")
                else:
                    st.markdown("#### 板块列表")
                    block_names = [b['name'] for b in blocks]
                    selected_block_name = st.selectbox("选择板块", ["-- 请选择 --"] + block_names, key="block_select")
                    
                    if selected_block_name == "-- 请选择 --":
                        st.warning("请选择通达信板块")
                    else:
                        for block in blocks:
                            if block['name'] == selected_block_name:
                                if st.button(f"选择板块: {block['name']}", key="confirm_block_select"):
                                    st.session_state['selected_block'] = block
                                    st.session_state['show_confirm'] = True
                
                if st.session_state.get('show_confirm', False) and 'selected_block' in st.session_state:
                    selected_block = st.session_state['selected_block']
                    st.markdown("---")
                    st.warning(f"⚠️ 确认将数据导入到板块: {selected_block['name']}")
                    
                    col_confirm1, col_confirm2 = st.columns(2)
                    with col_confirm1:
                        if st.button("✅ 确认导入", key="confirm_import_btn"):
                            if 'filtered_concepts' in st.session_state:
                                df_filtered = st.session_state['filtered_concepts']
                                if 'zscode' in df_filtered.columns:
                                    codes = df_filtered['zscode'].tolist()
                                    try:
                                        write_blk_file(selected_block['pinyin'], codes)
                                        st.success(f"✅ 成功导入 {len(codes)} 个概念指数到板块: {selected_block['name']}")
                                        st.session_state['show_block_import'] = False
                                        st.session_state['show_confirm'] = False
                                    except Exception as e:
                                        st.error(f"导入失败: {e}")
                                else:
                                    st.error("未找到指数代码列")
                            else:
                                st.error("请先进行分析获取数据")
                    with col_confirm2:
                        if st.button("❌ 取消", key="cancel_import_btn"):
                            st.session_state['show_confirm'] = False
            
            except Exception as e:
                st.error(f"读取板块配置失败: {e}")
        
        st.markdown("### 📈 成分股列表")
        if 'selected_concept' in st.session_state:
            concept_name = st.session_state['selected_concept']
            concept_code = st.session_state.get('selected_concept_code', '')
            st.subheader(f"📊 {concept_name}({concept_code}) 的成分股")
            
            # 成分股筛选条件
            st.markdown("#### 🔍 成分股筛选条件")
            col_comp1, col_comp2, col_comp3, col_comp4, col_comp5, col_comp6 = st.columns([1, 1, 1, 1, 1, 1])
            
            with col_comp1:
                comp_min_change = st.number_input("涨幅下限", 
                                                value=st.session_state.get('comp_min_change', 0.0),
                                                step=0.1,
                                                key="comp_min_change_input")
                comp_min_change = validate_and_fix_lower_bound(comp_min_change, -20.0)
            
            with col_comp2:
                comp_max_change = st.number_input("涨幅上限", 
                                                value=st.session_state.get('comp_max_change', 20.0),
                                                step=0.1,
                                                key="comp_max_change_input")
                comp_max_change = validate_and_fix_upper_bound(comp_max_change, 20.0)
            
            with col_comp3:
                comp_min_vr = st.number_input("量比下限", 
                                             value=st.session_state.get('comp_min_vr', 1.0),
                                             step=0.1,
                                             key="comp_min_vr_input")
                comp_min_vr = validate_and_fix_lower_bound(comp_min_vr, 0.1)
            
            with col_comp4:
                comp_min_amount = st.number_input("最低成交额(亿)", 
                                                 min_value=0, 
                                                 value=st.session_state.get('comp_min_amount', 5),
                                                 step=1,
                                                 key="comp_min_amount_input")
            
            with col_comp5:
                st.markdown('<p class="small-label">排序方式</p>', unsafe_allow_html=True)
                sort_type = st.selectbox(
                    "选择排序方式",
                    ["涨幅", "量比", "平均成交额"],
                    index=st.session_state.get('sort_type_index', 0),
                    key="sort_type_select"
                )
                st.session_state['sort_type_index'] = ["涨幅", "量比", "平均成交额"].index(sort_type)
            
            with col_comp6:
                st.markdown('<p class="small-label">N值</p>', unsafe_allow_html=True)
                n_value = st.number_input("前N个", 
                                          min_value=1, 
                                          max_value=100,
                                          value=st.session_state.get('n_value', 10),
                                          step=5,
                                          key="n_value_input")
                st.session_state['n_value'] = n_value
            
            # 新增一行：成交额超过指数平均成交额
            st.markdown('<p class="small-label">成交额筛选</p>', unsafe_allow_html=True)
            use_avg_amount_filter = st.checkbox(
                "股票成交额超过指数的平均成交额",
                value=st.session_state.get('use_avg_amount_filter', False),
                key="use_avg_amount_filter_checkbox"
            )
            st.session_state['use_avg_amount_filter'] = use_avg_amount_filter
            
            # 操作按钮
            col_btn1, col_btn2 = st.columns([1, 1])
            with col_btn1:
                if st.button("🔍 查询", key="query_component_btn"):
                    st.session_state['query_components'] = True
                    st.session_state['view_all_components'] = False
            with col_btn2:
                if st.button("📊 查看所有", key="view_all_btn"):
                    st.session_state['view_all_components'] = True
                    st.session_state['query_components'] = False
            
            # 保存筛选条件到 session_state
            st.session_state['comp_min_change'] = comp_min_change
            st.session_state['comp_max_change'] = comp_max_change
            st.session_state['comp_min_vr'] = comp_min_vr
            st.session_state['comp_min_amount'] = comp_min_amount
            
            st.divider()
            
            # 成分股筛选方案操作按钮
            col_comp_save1, col_comp_save2 = st.columns([1, 1])
            
            with col_comp_save1:
                if st.button("💾 保存成分股筛选方案", key="save_stock_filter_btn"):
                    stock_filter_data = {
                        'comp_min_change': comp_min_change,
                        'comp_max_change': comp_max_change,
                        'comp_min_vr': comp_min_vr,
                        'comp_min_amount': comp_min_amount,
                        'sort_type_index': st.session_state.get('sort_type_index', 0),
                        'n_value': n_value,
                        'use_avg_amount_filter': use_avg_amount_filter
                    }
                    
                    import json
                    stock_filter_path = os.path.join(workfile_dir, "concept_stock_filter.json")
                    with open(stock_filter_path, 'w', encoding='utf-8') as f:
                        json.dump(stock_filter_data, f, ensure_ascii=False, indent=2)
                    
                    st.success("✅ 成分股筛选方案已保存")
            
            with col_comp_save2:
                if st.button("🔄 重置成分股筛选方案", key="reset_stock_filter_btn"):
                    stock_filter_path = os.path.join(workfile_dir, "concept_stock_filter.json")
                    
                    if os.path.exists(stock_filter_path):
                        try:
                            os.remove(stock_filter_path)
                            st.success("✅ 成分股筛选方案已重置")
                            st.rerun()
                        except Exception as e:
                            st.error(f"删除成分股筛选方案失败: {e}")
                    else:
                        st.info("无成分股筛选方案需要重置")
            
            # 查看所有功能
            if st.session_state.get('view_all_components', False):
                st.markdown(f"#### 📊 查看所有：{sort_type} {n_value} 个概念指数的成分股")
                
                if 'filtered_concepts' in st.session_state:
                    df_concepts = st.session_state['filtered_concepts'].copy()
                    
                    # 根据排序方式选择前N个概念指数
                    if sort_type == "涨幅":
                        if 'change' in df_concepts.columns:
                            df_concepts = df_concepts.sort_values('change', ascending=False)
                        elif '涨幅%' in df_concepts.columns:
                            df_concepts = df_concepts.sort_values('涨幅%', ascending=False)
                    elif sort_type == "量比":
                        if 'volume_ratio' in df_concepts.columns:
                            df_concepts = df_concepts.sort_values('volume_ratio', ascending=False)
                        elif '量比' in df_concepts.columns:
                            df_concepts = df_concepts.sort_values('量比', ascending=False)
                    elif sort_type == "平均成交额":
                        if 'avg_amount' in df_concepts.columns:
                            df_concepts = df_concepts.sort_values('avg_amount', ascending=False)
                        elif '平均成交额(亿)' in df_concepts.columns:
                            df_concepts = df_concepts.sort_values('平均成交额(亿)', ascending=False)
                    
                    # 取前N个
                    top_n_concepts = df_concepts.head(n_value)
                    
                    # 汇总所有成分股
                    all_stocks = []
                    for _, concept in top_n_concepts.iterrows():
                        concept_code = concept.get('zscode', '')
                        if concept_code:
                            try:
                                stocks = concept_service.get_concept_component_stocks_detail(concept_code)
                                if len(stocks) > 0:
                                    stocks['所属概念'] = concept.get('zsname', '')
                                    all_stocks.append(stocks)
                            except Exception as e:
                                continue
                    
                    if len(all_stocks) > 0:
                        # 合并所有数据
                        df_all = pd.concat(all_stocks, ignore_index=True)
                        
                        # 应用筛选条件（先不去重，因为需要计算每个概念的平均成交额）
                        df_filtered = df_all.copy()
                        
                        # 如果启用了超过指数平均成交额的筛选
                        use_avg_filter = st.session_state.get('use_avg_amount_filter', False)
                        if use_avg_filter and '所属概念' in df_filtered.columns and '成交额' in df_filtered.columns:
                            # 计算每个概念的平均成交额
                            concept_avg_amount = df_filtered.groupby('所属概念')['成交额'].mean()
                            
                            # 筛选出成交额超过所属概念平均成交额的股票
                            df_filtered = df_filtered[
                                df_filtered.apply(
                                    lambda row: row['成交额'] >= concept_avg_amount.get(row['所属概念'], 0),
                                    axis=1
                                )
                            ]
                        
                        # 去重（同一股票可能在多个概念中）
                        if '股票代码' in df_filtered.columns:
                            df_filtered = df_filtered.drop_duplicates(subset=['股票代码'])
                        
                        # 应用涨幅筛选
                        if '涨幅' in df_filtered.columns:
                            df_filtered = df_filtered[
                                (df_filtered['涨幅'] >= comp_min_change) & 
                                (df_filtered['涨幅'] <= comp_max_change)
                            ]
                        
                        # 应用最低成交额筛选
                        if '成交额' in df_filtered.columns:
                            df_filtered = df_filtered[
                                df_filtered['成交额'] >= comp_min_amount * 100000000
                            ]
                        
                        # 按涨幅从高到低排序
                        if '涨幅' in df_filtered.columns:
                            df_filtered = df_filtered.sort_values('涨幅', ascending=False)
                        
                        # 调整列名和单位
                        df_comp = df_filtered.copy()
                        
                        if '成交额' in df_comp.columns:
                            df_comp['成交额(亿)'] = df_comp['成交额'] / 100000000
                        
                        # 选择并重新排列列
                        display_cols = ['股票代码', '股票名称', '所属概念', '涨幅', '价格', '成交额(亿)']
                        df_comp_display = df_comp[[col for col in display_cols if col in df_comp.columns]]
                        
                        # 显示汇总的成分股列表
                        st.dataframe(
                            df_comp_display.style.applymap(
                                lambda x: format_change_color(x) if pd.notna(x) else "", 
                                subset=['涨幅']
                            ).format(
                                precision=2,
                                subset=['涨幅', '价格', '成交额(亿)']
                            ),
                            use_container_width=True,
                            hide_index=True
                        )
                        
                        st.success(f"✅ 共找到 {len(df_comp_display)} 只成分股")
                        
                        if st.button("💾 保存到多因子股票池", key="save_all_to_multi_factor_btn"):
                            concept_stock_path = os.path.join(workfile_dir, "concept_stock_list.csv")
                            df_comp_display.to_csv(concept_stock_path, index=False, encoding='utf-8-sig')
                            st.success(f"✅ 已保存 {len(df_comp_display)} 只成分股到 workfile/concept_stock_list.csv")
                    else:
                        st.info("未找到成分股")
                else:
                    st.warning("请先进行筛选")
            
            # 单个概念指数的成分股
            elif concept_code:
                try:
                    component_stocks = concept_service.get_concept_component_stocks_detail(concept_code)
                    if len(component_stocks) > 0:
                        # 应用筛选条件
                        df_filtered = component_stocks.copy()
                        
                        # 如果启用了超过指数平均成交额的筛选
                        use_avg_filter = st.session_state.get('use_avg_amount_filter', False)
                        if use_avg_filter and '成交额' in df_filtered.columns:
                            # 计算该概念指数的平均成交额
                            concept_avg_amount = df_filtered['成交额'].mean()
                            
                            # 筛选出成交额超过平均成交额的股票
                            df_filtered = df_filtered[
                                df_filtered['成交额'] >= concept_avg_amount
                            ]
                        
                        # 应用涨幅和最低成交额筛选
                        if st.session_state.get('query_components', False) or use_avg_filter:
                            # 涨幅筛选
                            if '涨幅' in df_filtered.columns:
                                df_filtered = df_filtered[
                                    (df_filtered['涨幅'] >= comp_min_change) & 
                                    (df_filtered['涨幅'] <= comp_max_change)
                                ]
                            
                            # 最低成交额筛选
                            if '成交额' in df_filtered.columns:
                                df_filtered = df_filtered[
                                    df_filtered['成交额'] >= comp_min_amount * 100000000
                                ]
                        
                        # 按涨幅从高到低排序
                        if '涨幅' in df_filtered.columns:
                            df_filtered = df_filtered.sort_values('涨幅', ascending=False)
                        
                        # 调整列名和单位
                        df_comp = df_filtered.copy()
                        
                        # 调整列顺序：股票代码、股票名称、涨幅、价格、成交额（亿）
                        if '成交额' in df_comp.columns:
                            df_comp['成交额(亿)'] = df_comp['成交额'] / 100000000
                        
                        # 选择并重新排列列
                        display_cols = ['股票代码', '股票名称', '涨幅', '价格', '成交额(亿)']
                        df_comp_display = df_comp[[col for col in display_cols if col in df_comp.columns]]
                        
                        # 显示成分股列表（带颜色）
                        st.dataframe(
                            df_comp_display.style.applymap(
                                lambda x: format_change_color(x) if pd.notna(x) else "", 
                                subset=['涨幅']
                            ).format(
                                precision=2,
                                subset=['涨幅', '价格', '成交额(亿)']
                            ),
                            use_container_width=True,
                            hide_index=True
                        )
                        
                        st.divider()
                        
                        # 成分股导出和导入功能
                        st.markdown("### 📥 成分股导出功能")
                        col_comp1, col_comp2, col_comp3, col_comp4 = st.columns(4)
                        
                        with col_comp1:
                            if st.button("📄 导出成分股 CSV", key="export_component_csv_btn"):
                                csv = component_stocks.to_csv(index=False, encoding='utf-8-sig')
                                st.download_button(
                                    label="⬇️ 下载成分股 CSV",
                                    data=csv,
                                    file_name=f"component_stocks_{concept_code}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                                    mime="text/csv"
                                )
                        
                        with col_comp2:
                            if st.button("💾 保存到多因子股票池", key="save_to_multi_factor_btn"):
                                concept_stock_path = os.path.join(workfile_dir, "concept_stock_list.csv")
                                component_stocks.to_csv(concept_stock_path, index=False, encoding='utf-8-sig')
                                st.success(f"✅ 已保存 {len(component_stocks)} 只成分股到 workfile/concept_stock_list.csv")
                        
                        with col_comp3:
                            if st.button("📂 导入成分股到通达信板块", key="import_component_tdx_btn"):
                                st.session_state['show_component_block_import'] = True
                        
                        # 成分股导入通达信板块
                        if st.session_state.get('show_component_block_import', False):
                            st.markdown("---")
                            st.markdown("### 📂 成分股通达信板块选择")
                            
                            comp_block_search = st.text_input("输入板块名称搜索", placeholder="输入板块名称...", key="comp_block_search")
                            
                            try:
                                comp_blocks = read_blocknew_cfg()
                                
                                if comp_block_search:
                                    comp_matched = find_best_match(comp_block_search, comp_blocks)
                                    if comp_matched:
                                        st.success(f"找到匹配板块: {comp_matched['name']}")
                                        if st.button(f"选择板块: {comp_matched['name']}", key="comp_select_matched_block"):
                                            st.session_state['selected_comp_block'] = comp_matched
                                            st.session_state['show_comp_confirm'] = True
                                    else:
                                        st.warning("未找到匹配板块")
                                else:
                                    st.markdown("#### 板块列表")
                                    comp_block_names = [b['name'] for b in comp_blocks]
                                    comp_selected_block_name = st.selectbox("选择板块", ["-- 请选择 --"] + comp_block_names, key="comp_block_select")
                                    
                                    if comp_selected_block_name == "-- 请选择 --":
                                        st.warning("请选择通达信板块")
                                    else:
                                        for comp_block in comp_blocks:
                                            if comp_block['name'] == comp_selected_block_name:
                                                if st.button(f"选择板块: {comp_block['name']}", key="comp_confirm_block_select"):
                                                    st.session_state['selected_comp_block'] = comp_block
                                                    st.session_state['show_comp_confirm'] = True
                                
                                if st.session_state.get('show_comp_confirm', False) and 'selected_comp_block' in st.session_state:
                                    selected_comp_block = st.session_state['selected_comp_block']
                                    st.markdown("---")
                                    st.warning(f"⚠️ 确认将成分股导入到板块: {selected_comp_block['name']}")
                                    
                                    col_comp_confirm1, col_comp_confirm2 = st.columns(2)
                                    with col_comp_confirm1:
                                        if st.button("✅ 确认导入成分股", key="comp_confirm_import_btn"):
                                            if '股票代码' in component_stocks.columns:
                                                comp_codes = component_stocks['股票代码'].tolist()
                                                try:
                                                    write_blk_file(selected_comp_block['pinyin'], comp_codes)
                                                    st.success(f"✅ 成功导入 {len(comp_codes)} 只股票到板块: {selected_comp_block['name']}")
                                                    st.session_state['show_component_block_import'] = False
                                                    st.session_state['show_comp_confirm'] = False
                                                except Exception as e:
                                                    st.error(f"导入失败: {e}")
                                            else:
                                                st.error("未找到股票代码列")
                                    with col_comp_confirm2:
                                        if st.button("❌ 取消", key="comp_cancel_import_btn"):
                                            st.session_state['show_comp_confirm'] = False
                            
                            except Exception as e:
                                st.error(f"读取板块配置失败: {e}")
                    else:
                        st.info("未找到成分股数据")
                except Exception as e:
                    st.error(f"获取成分股失败: {e}")
        else:
            st.info("请在概念指数列表中点击指数名称右侧的「查看」按钮查看成分股")
    
    st.divider()
    
    # 产生概念指数分析报告按钮 - 放在页面最后
    st.markdown("### 📊 报告功能")
    
    if st.button("📊 产生概念指数分析报告", type="primary", key="generate_report_btn_end"):
        # 检查前置条件
        has_concept_list = 'filtered_concepts' in st.session_state and len(st.session_state['filtered_concepts']) > 0
        has_component_list = False
        
        # 检查是否有筛选后的成分股数据
        if 'query_components' in st.session_state or 'view_all_components' in st.session_state or 'selected_concept_code' in st.session_state:
            has_component_list = True
        
        if not has_concept_list or not has_component_list:
            st.error("无法产生概念指数分析报告：缺少筛选后的概念指数列表或成分股列表")
        else:
            # 生成报告
            with st.spinner("正在生成概念指数分析报告..."):
                # 1. 收集筛选条件
                filter_criteria = st.session_state.get('current_criteria', {})
                filter_date = st.session_state.get('filter_date_display', '')
                
                # 2. 收集概念指数列表
                concept_list = st.session_state.get('filtered_concepts', pd.DataFrame())
                
                # 3. 收集成分股列表
                component_list = pd.DataFrame()
                
                if 'view_all_components' in st.session_state and st.session_state['view_all_components']:
                    # 如果是查看所有模式，重新获取数据
                    if 'filtered_concepts' in st.session_state:
                        df_concepts = st.session_state['filtered_concepts'].copy()
                        sort_type = ["涨幅", "量比", "平均成交额"][st.session_state.get('sort_type_index', 0)]
                        n_value = st.session_state.get('n_value', 10)
                        
                        if sort_type == "涨幅":
                            if 'change' in df_concepts.columns:
                                df_concepts = df_concepts.sort_values('change', ascending=False)
                            elif '涨幅%' in df_concepts.columns:
                                df_concepts = df_concepts.sort_values('涨幅%', ascending=False)
                        elif sort_type == "量比":
                            if 'volume_ratio' in df_concepts.columns:
                                df_concepts = df_concepts.sort_values('volume_ratio', ascending=False)
                            elif '量比' in df_concepts.columns:
                                df_concepts = df_concepts.sort_values('量比', ascending=False)
                        elif sort_type == "平均成交额":
                            if 'avg_amount' in df_concepts.columns:
                                df_concepts = df_concepts.sort_values('avg_amount', ascending=False)
                            elif '平均成交额(亿)' in df_concepts.columns:
                                df_concepts = df_concepts.sort_values('平均成交额(亿)', ascending=False)
                        
                        top_n_concepts = df_concepts.head(n_value)
                        all_stocks = []
                        for _, concept in top_n_concepts.iterrows():
                            concept_code = concept.get('zscode', '')
                            if concept_code:
                                try:
                                    stocks = concept_service.get_concept_component_stocks_detail(concept_code)
                                    if len(stocks) > 0:
                                        stocks['所属概念'] = concept.get('zsname', '')
                                        all_stocks.append(stocks)
                                except Exception as e:
                                    continue
                        
                        if len(all_stocks) > 0:
                            df_all = pd.concat(all_stocks, ignore_index=True)
                            
                            # 应用超过指数平均成交额筛选
                            use_avg_filter = st.session_state.get('use_avg_amount_filter', False)
                            if use_avg_filter and '所属概念' in df_all.columns and '成交额' in df_all.columns:
                                concept_avg_amount = df_all.groupby('所属概念')['成交额'].mean()
                                df_all = df_all[
                                    df_all.apply(
                                        lambda row: row['成交额'] >= concept_avg_amount.get(row['所属概念'], 0),
                                        axis=1
                                    )
                                ]
                            
                            # 去重
                            if '股票代码' in df_all.columns:
                                df_all = df_all.drop_duplicates(subset=['股票代码'])
                            component_list = df_all
                elif 'query_components' in st.session_state and st.session_state['query_components']:
                    if 'selected_concept_code' in st.session_state:
                        concept_code = st.session_state['selected_concept_code']
                        try:
                            component_list = concept_service.get_concept_component_stocks_detail(concept_code)
                            
                            # 应用超过指数平均成交额筛选
                            use_avg_filter = st.session_state.get('use_avg_amount_filter', False)
                            if use_avg_filter and '成交额' in component_list.columns:
                                concept_avg_amount = component_list['成交额'].mean()
                                component_list = component_list[
                                    component_list['成交额'] >= concept_avg_amount
                                ]
                        except Exception as e:
                            pass
                elif 'selected_concept_code' in st.session_state:
                    concept_code = st.session_state['selected_concept_code']
                    try:
                        component_list = concept_service.get_concept_component_stocks_detail(concept_code)
                        
                        # 应用超过指数平均成交额筛选
                        use_avg_filter = st.session_state.get('use_avg_amount_filter', False)
                        if use_avg_filter and '成交额' in component_list.columns:
                            concept_avg_amount = component_list['成交额'].mean()
                            component_list = component_list[
                                component_list['成交额'] >= concept_avg_amount
                            ]
                    except Exception as e:
                        pass
                
                # 4. 构建报告内容
                report_content = f"# 概念指数分析报告\n\n"
                report_content += f"## 一、筛选条件\n\n"
                report_content += f"- **筛选日期**: {filter_date}\n"
                
                if 'min_change' in filter_criteria or 'max_change' in filter_criteria:
                    report_content += f"- **涨幅范围**: {filter_criteria.get('min_change', 0)}% 到 {filter_criteria.get('max_change', 20)}%\n"
                
                if 'min_volume_ratio' in filter_criteria or 'max_volume_ratio' in filter_criteria:
                    report_content += f"- **量比范围**: {filter_criteria.get('min_volume_ratio', 1.0)} 到 {filter_criteria.get('max_volume_ratio', 10.0)}\n"
                
                if 'min_concept_amount' in filter_criteria:
                    report_content += f"- **指数最低成交额**: {filter_criteria.get('min_concept_amount', 0)}亿\n"
                
                if 'min_stock_amount' in filter_criteria:
                    report_content += f"- **个股最低成交额**: {filter_criteria.get('min_stock_amount', 0)}亿\n"
                
                use_avg_filter = st.session_state.get('use_avg_amount_filter', False)
                if use_avg_filter:
                    report_content += f"- **股票成交额超过指数的平均成交额**: 是\n"
                
                report_content += f"\n## 二、概念指数列表（共{len(concept_list)}个）\n\n"
                
                if len(concept_list) > 0:
                    df_concept_display = concept_list.copy()
                    if 'zscode' in df_concept_display.columns:
                        df_concept_display = df_concept_display.rename(columns={'zscode': '指数代码'})
                    if 'zsname' in df_concept_display.columns:
                        df_concept_display = df_concept_display.rename(columns={'zsname': '指数名称'})
                    if 'change' in df_concept_display.columns:
                        df_concept_display = df_concept_display.rename(columns={'change': '涨幅%'})
                    if 'volume_ratio' in df_concept_display.columns:
                        df_concept_display = df_concept_display.rename(columns={'volume_ratio': '量比'})
                    if 'amount' in df_concept_display.columns:
                        df_concept_display['成交额(亿)'] = df_concept_display['amount'] / 100000000
                    if 'stock_count' in df_concept_display.columns:
                        df_concept_display = df_concept_display.rename(columns={'stock_count': '股票数量'})
                    if 'avg_amount' in df_concept_display.columns:
                        df_concept_display['平均成交额(亿)'] = df_concept_display['avg_amount'] / 100000000
                    
                    display_cols = ['指数代码', '指数名称', '涨幅%', '量比', '成交额(亿)', '股票数量', '平均成交额(亿)']
                    available_cols = [col for col in display_cols if col in df_concept_display.columns]
                    df_concept_table = df_concept_display[available_cols].head(20)
                    
                    report_content += df_concept_table.to_string(index=False)
                    if len(df_concept_display) > 20:
                        report_content += f"\n\n（显示前20个，共{len(df_concept_display)}个）"
                
                report_content += f"\n\n## 三、成分股列表（共{len(component_list)}只）\n\n"
                
                if len(component_list) > 0:
                    df_comp_display = component_list.copy()
                    if '成交额' in df_comp_display.columns:
                        df_comp_display['成交额(亿)'] = df_comp_display['成交额'] / 100000000
                    
                    display_cols = ['股票代码', '股票名称', '所属概念', '涨幅', '价格', '成交额(亿)']
                    available_cols = [col for col in display_cols if col in df_comp_display.columns]
                    df_comp_table = df_comp_display[available_cols].head(30)
                    
                    report_content += df_comp_table.to_string(index=False)
                    if len(df_comp_display) > 30:
                        report_content += f"\n\n（显示前30只，共{len(df_comp_display)}只）"
                
                report_content += f"\n\n## 四、AI解读\n\n"
                
                # 5. 调用AI进行分析
                ai_analysis = ""
                default_config = llm_config.get_default_config()
                if default_config:
                    llm_manager.config = default_config
                    
                    prompt = f"""请作为专业的股票分析师，分析以下概念指数分析报告。

{report_content}

请从以下几个方面进行分析：
1. 整体市场热点和趋势分析
2. 概念指数表现分析（涨幅、量比、成交额等）
3. 成分股分析（强势股特征、资金流向等）
4. 投资建议和风险提示

请用简洁、专业的语言进行分析，控制在500字以内。"""
                    
                    try:
                        ai_response, ai_error = llm_manager.chat(prompt)
                        if ai_error:
                            ai_analysis = f"AI分析失败: {ai_error}"
                        elif ai_response:
                            ai_analysis = ai_response
                        else:
                            ai_analysis = "AI未返回结果"
                        report_content += ai_analysis
                    except Exception as e:
                        ai_analysis = f"AI分析失败: {str(e)}"
                        report_content += ai_analysis
                else:
                    ai_analysis = "未配置大模型，无法进行AI分析"
                    report_content += ai_analysis
                
                # 6. 自动保存报告到 workfile 目录
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"concept_analysis_report_{timestamp}.md"
                current_file_dir = os.path.dirname(os.path.abspath(__file__))
                workfile_dir = os.path.join(current_file_dir, "workfile")
                
                if not os.path.exists(workfile_dir):
                    os.makedirs(workfile_dir)
                
                filepath = os.path.join(workfile_dir, filename)
                
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(report_content)
                
                st.success(f"✅ 报告已生成并保存: {filename}")
                
                # 7. 显示报告内容
                st.markdown("---")
                st.markdown("# 📊 概念指数分析报告")
                
                with st.expander("📋 一、筛选条件", expanded=True):
                    st.markdown(f"- **筛选日期**: {filter_date}")
                    if 'min_change' in filter_criteria or 'max_change' in filter_criteria:
                        st.markdown(f"- **涨幅范围**: {filter_criteria.get('min_change', 0)}% 到 {filter_criteria.get('max_change', 20)}%")
                    if 'min_volume_ratio' in filter_criteria or 'max_volume_ratio' in filter_criteria:
                        st.markdown(f"- **量比范围**: {filter_criteria.get('min_volume_ratio', 1.0)} 到 {filter_criteria.get('max_volume_ratio', 10.0)}")
                    if 'min_concept_amount' in filter_criteria:
                        st.markdown(f"- **指数最低成交额**: {filter_criteria.get('min_concept_amount', 0)}亿")
                    if 'min_stock_amount' in filter_criteria:
                        st.markdown(f"- **个股最低成交额**: {filter_criteria.get('min_stock_amount', 0)}亿")
                    use_avg_filter = st.session_state.get('use_avg_amount_filter', False)
                    if use_avg_filter:
                        st.markdown(f"- **股票成交额超过指数的平均成交额**: 是")
                
                with st.expander(f"📈 二、概念指数列表（共{len(concept_list)}个）", expanded=True):
                    if len(concept_list) > 0:
                        df_concept_display = concept_list.copy()
                        if 'zscode' in df_concept_display.columns:
                            df_concept_display = df_concept_display.rename(columns={'zscode': '指数代码'})
                        if 'zsname' in df_concept_display.columns:
                            df_concept_display = df_concept_display.rename(columns={'zsname': '指数名称'})
                        if 'change' in df_concept_display.columns:
                            df_concept_display = df_concept_display.rename(columns={'change': '涨幅%'})
                        if 'volume_ratio' in df_concept_display.columns:
                            df_concept_display = df_concept_display.rename(columns={'volume_ratio': '量比'})
                        if 'amount' in df_concept_display.columns:
                            df_concept_display['成交额(亿)'] = df_concept_display['amount'] / 100000000
                        if 'stock_count' in df_concept_display.columns:
                            df_concept_display = df_concept_display.rename(columns={'stock_count': '股票数量'})
                        if 'avg_amount' in df_concept_display.columns:
                            df_concept_display['平均成交额(亿)'] = df_concept_display['avg_amount'] / 100000000
                        
                        display_cols = ['指数代码', '指数名称', '涨幅%', '量比', '成交额(亿)', '股票数量', '平均成交额(亿)']
                        available_cols = [col for col in display_cols if col in df_concept_display.columns]
                        df_concept_table = df_concept_display[available_cols]
                        
                        st.dataframe(
                            df_concept_table.style.applymap(
                                lambda x: format_change_color(x) if pd.notna(x) else "", 
                                subset=['涨幅%']
                            ).format(
                                precision=2,
                                subset=['涨幅%', '量比', '平均成交额(亿)']
                            ).format(
                                precision=1,
                                subset=['成交额(亿)']
                            ).format(
                                precision=0,
                                subset=['股票数量']
                            ),
                            use_container_width=True,
                            hide_index=True
                        )
                
                with st.expander(f"📊 三、成分股列表（共{len(component_list)}只）", expanded=True):
                    if len(component_list) > 0:
                        df_comp_display = component_list.copy()
                        if '成交额' in df_comp_display.columns:
                            df_comp_display['成交额(亿)'] = df_comp_display['成交额'] / 100000000
                        
                        display_cols = ['股票代码', '股票名称', '所属概念', '涨幅', '价格', '成交额(亿)']
                        available_cols = [col for col in display_cols if col in df_comp_display.columns]
                        df_comp_table = df_comp_display[available_cols]
                        
                        st.dataframe(
                            df_comp_table.style.applymap(
                                lambda x: format_change_color(x) if pd.notna(x) else "", 
                                subset=['涨幅']
                            ).format(
                                precision=2,
                                subset=['涨幅', '价格', '成交额(亿)']
                            ),
                            use_container_width=True,
                            hide_index=True
                        )
                
                with st.expander("🤖 四、AI解读", expanded=True):
                    if ai_analysis:
                        st.markdown(ai_analysis)
                    else:
                        st.info("AI分析未生成")
