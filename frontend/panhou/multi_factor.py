import streamlit as st
import pandas as pd
import sys
import os
import json
from datetime import datetime
import duckdb
from shared.tdxdata.blk.getblk_stock import read_blocknew_cfg, write_blk_file, read_blk_file

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(os.path.dirname(current_dir))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from shared.tdxdata.db_config import get_db_path
from .indicator_service import IndicatorService

def get_latest_trade_date():
    """获取最新交易日"""
    db_path = get_db_path()
    with duckdb.connect(db_path) as conn:
        try:
            df = conn.execute("""
                SELECT MAX(trade_date) as max_date 
                FROM kline_daily
            """).df()
            if len(df) > 0 and pd.notna(df.iloc[0]['max_date']):
                return df.iloc[0]['max_date']
            return None
        except Exception as e:
            print(f"获取最新交易日失败: {e}")
            return None

workfile_dir = os.path.join(current_dir, "workfile")
if not os.path.exists(workfile_dir):
    os.makedirs(workfile_dir)

def load_filter_config():
    filter_path = os.path.join(workfile_dir, "duoyinzi_filter.json")
    if os.path.exists(filter_path):
        try:
            with open(filter_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"加载筛选条件失败: {e}")
    return None

def get_default_config():
    return {
        "use_concept_pool": False,
        "use_tdx_blocks": False,
        "use_full_market": False,
        "enabled_factors": ["成交量", "GBLW"],
        "factor_configs": {
            "成交量": {
                "vol5_gt_vol60": True,
                "gt_vol5": False,
                "gt_vol60": False,
                "threshold": 1.5,
                "weight": 1.0
            },
            "GBLW": {
                "sumfc": "BENCH2",
                "sumtype": 2,
                "sumdar": "正",
                "weight": 1.0
            }
        },
        "period_weight_enabled": False,
        "weight_day": 1.0,
        "weight_60m": 1.0,
        "weight_30m": 1.0
    }

def load_stock_list():
    stock_list_path = os.path.join(workfile_dir, "duoyinzi_stock_list.csv")
    if os.path.exists(stock_list_path):
        try:
            df = pd.read_csv(stock_list_path, encoding='utf-8-sig', dtype={'代码': str})
            return df
        except Exception as e:
            print(f"加载股票列表失败: {e}")
    return None


def get_stocklist_map(db_path):
    """获取股票代码到名称的映射"""
    with duckdb.connect(db_path) as conn:
        try:
            df = conn.execute("""
                SELECT code, name 
                FROM stocklist
            """).df()
            return dict(zip(df['code'], df['name']))
        except Exception as e:
            print(f"获取股票列表映射失败: {e}")
            return {}

def show_duoyinzi():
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
    
    st.header("📊 盘后分析 - 多因子选股")
    
    # 获取最新交易日
    latest_trade_date = get_latest_trade_date()
    if not latest_trade_date:
        latest_trade_date = datetime.now().date()
    
    # 日期选择
    col_date, _ = st.columns([1, 4])
    with col_date:
        selected_date = st.date_input("筛选日期", value=latest_trade_date, key="duoyinzi_filter_date")
    
    st.divider()
    
    saved_config = load_filter_config()
    default_config = get_default_config()
    config = saved_config if saved_config else default_config
    
    if 'stock_list_loaded' not in st.session_state:
        df_stock_list = load_stock_list()
        if df_stock_list is not None:
            st.session_state['result_data'] = df_stock_list
            st.session_state['calculate_scores'] = True
        st.session_state['stock_list_loaded'] = True
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 📋 股票池筛选区")
        
        use_concept_pool = st.checkbox("使用概念指数股票池", value=config.get("use_concept_pool", False))
        if use_concept_pool:
            concept_stock_path = os.path.join(workfile_dir, "concept_stock_list.csv")
            if os.path.exists(concept_stock_path):
                st.success("✅ 找到概念指数股票池文件")
            else:
                st.warning("⚠️ 未找到概念指数股票池文件，请先在概念指数分析中保存")
        
        use_tdx_blocks = st.checkbox("使用通达信自定义板块", value=config.get("use_tdx_blocks", False))
        selected_blocks = []
        if use_tdx_blocks:
            try:
                blocks = read_blocknew_cfg()
                
                st.markdown("#### 选择通达信板块")
                block_search = st.text_input("搜索板块", placeholder="输入板块名称搜索...", key="tdx_block_search")
                
                filtered_blocks = blocks
                if block_search:
                    filtered_blocks = [b for b in blocks if block_search.lower() in b['name'].lower()]
                
                st.markdown(f"找到 {len(filtered_blocks)} 个板块")
                
                if len(filtered_blocks) > 0:
                    page_size = 20
                    total_pages = (len(filtered_blocks) + page_size - 1) // page_size
                    
                    if total_pages > 1:
                        page = st.number_input("页码", min_value=1, max_value=total_pages, value=1, step=1)
                    else:
                        page = 1
                    
                    start_idx = (page - 1) * page_size
                    end_idx = min(start_idx + page_size, len(filtered_blocks))
                    page_blocks = filtered_blocks[start_idx:end_idx]
                    
                    st.markdown(f"显示第 {page}/{total_pages} 页 ({start_idx+1}-{end_idx})")
                    
                    for block in page_blocks:
                        if st.checkbox(f"📁 {block['name']}", key=f"block_{block['name']}"):
                            selected_blocks.append(block)
                else:
                    st.info("没有匹配的板块")
                
                if len(selected_blocks) > 0:
                    st.info(f"已选择 {len(selected_blocks)} 个板块")
            except Exception as e:
                st.error(f"读取通达信板块失败: {e}")
        
        use_full_market = st.checkbox("使用全市场股票池", value=config.get("use_full_market", False))
        
        st.divider()
        
        st.markdown("### 🔧 因子配置区")
        
        enabled_factors = []
        factor_configs = {}
        
        st.markdown("#### 成交量指标")
        volume_enabled = st.checkbox("启用成交量指标", value="成交量" in config.get("enabled_factors", ["成交量", "GBLW"]))
        if volume_enabled:
            enabled_factors.append("成交量")
            vol_config = config.get("factor_configs", {}).get("成交量", {})
            vol_vol5_gt_vol60 = st.checkbox("vol5 > vol60", value=vol_config.get("vol5_gt_vol60", True))
            vol_gt_vol5 = st.checkbox("vol > vol5", value=vol_config.get("gt_vol5", False))
            vol_gt_vol60 = st.checkbox("vol > vol60", value=vol_config.get("gt_vol60", False))
            vol_threshold = st.number_input("成交量突破倍数", value=vol_config.get("threshold", 1.5), format="%.1f")
            volume_weight = st.slider("成交量权重", 0.5, 2.0, vol_config.get("weight", 1.0))
            factor_configs["成交量"] = {
                "vol5_gt_vol60": vol_vol5_gt_vol60,
                "gt_vol5": vol_gt_vol5,
                "gt_vol60": vol_gt_vol60,
                "threshold": vol_threshold,
                "weight": volume_weight
            }
        
        st.markdown("#### GBLW 指标")
        gblw_enabled = st.checkbox("启用 GBLW 指标", value="GBLW" in config.get("enabled_factors", ["成交量", "GBLW"]))
        if gblw_enabled:
            enabled_factors.append("GBLW")
            gblw_config = config.get("factor_configs", {}).get("GBLW", {})
            sumfc_options = ["BENCH1", "BENCH2", "BENCH3", "BENCH4"]
            default_sumfc_idx = sumfc_options.index(gblw_config.get("sumfc", "BENCH2"))
            sumfc_threshold = st.selectbox("sumFC 阈值", sumfc_options, index=default_sumfc_idx, format_func=lambda x: f"≥ {x}")
            sumtype_threshold = st.selectbox("sumType 阈值（≥）", [0, 1, 2, 3, 4, 5], index=gblw_config.get("sumtype", 2))
            sumdar_option = st.selectbox("方向", ["正", "负"], index=0 if gblw_config.get("sumdar", "正") == "正" else 1)
            gblw_weight = st.slider("GBLW 权重", 0.5, 2.0, gblw_config.get("weight", 1.0))
            factor_configs["GBLW"] = {
                "sumfc": sumfc_threshold,
                "sumtype": sumtype_threshold,
                "sumdar": sumdar_option,
                "weight": gblw_weight
            }
        
        st.markdown("#### volPOS 指标")
        volpos_enabled = st.checkbox("启用 volPOS 指标", value="volPOS" in config.get("enabled_factors", []))
        if volpos_enabled:
            enabled_factors.append("volPOS")
            volpos_config = config.get("factor_configs", {}).get("volPOS", {})
            bvsumrate_threshold = st.slider("bvsumrate 阈值（≥）", 0, 110, volpos_config.get("bvsumrate", 50), step=5)
            volpos_weight = st.slider("volPOS 权重", 0.5, 2.0, volpos_config.get("weight", 1.0))
            factor_configs["volPOS"] = {
                "bvsumrate": bvsumrate_threshold,
                "weight": volpos_weight
            }
        
        st.markdown("#### MAT 指标")
        mat_enabled = st.checkbox("启用 MAT 指标", value="MAT" in config.get("enabled_factors", []))
        if mat_enabled:
            enabled_factors.append("MAT")
            mat_config = config.get("factor_configs", {}).get("MAT", {})
            price_gt_fcma3 = st.checkbox("价格 > FCMA3", value=mat_config.get("price_gt_fcma3", False))
            price_gt_fcma4 = st.checkbox("价格 > FCMA4", value=mat_config.get("price_gt_fcma4", True))
            price_gt_fcma5 = st.checkbox("价格 > FCMA5", value=mat_config.get("price_gt_fcma5", False))
            mat_weight = st.slider("MAT 权重", 0.5, 2.0, mat_config.get("weight", 1.0))
            factor_configs["MAT"] = {
                "price_gt_fcma3": price_gt_fcma3,
                "price_gt_fcma4": price_gt_fcma4,
                "price_gt_fcma5": price_gt_fcma5,
                "weight": mat_weight
            }
        
        st.markdown("#### MACD 指标")
        macd_enabled = st.checkbox("启用 MACD 指标", value="MACD" in config.get("enabled_factors", []))
        if macd_enabled:
            enabled_factors.append("MACD")
            macd_config = config.get("factor_configs", {}).get("MACD", {})
            macd_goldencross = st.checkbox("MACD 金叉", value=macd_config.get("goldencross", False))
            macd_dif_gt0 = st.checkbox("DIF > 0", value=macd_config.get("dif_gt0", False))
            macd_value_gt0 = st.checkbox("MACD 值 > 0", value=macd_config.get("value_gt0", False))
            macd_weight = st.slider("MACD 权重", 0.5, 2.0, macd_config.get("weight", 1.0))
            factor_configs["MACD"] = {
                "goldencross": macd_goldencross,
                "dif_gt0": macd_dif_gt0,
                "value_gt0": macd_value_gt0,
                "weight": macd_weight
            }
        
        st.markdown("#### 周期权重")
        period_weight_enabled = st.checkbox("启用周期权重", value=config.get("period_weight_enabled", False))
        if period_weight_enabled:
            weight_day = st.slider("日线权重", 0.5, 2.0, config.get("weight_day", 1.5))
            weight_60m = st.slider("60M 权重", 0.5, 2.0, config.get("weight_60m", 1.0))
            weight_30m = st.slider("30M 权重", 0.5, 2.0, config.get("weight_30m", 0.8))
        else:
            weight_day = 1.0
            weight_60m = 1.0
            weight_30m = 1.0
        
        col_btn_reset_filter, col_btn_save, col_btn_calc = st.columns(3)
        with col_btn_reset_filter:
            if st.button("🔄 重置筛选条件"):
                st.session_state['calculate_scores'] = False
                if 'result_data' in st.session_state:
                    del st.session_state['result_data']
                if 'stock_list_loaded' in st.session_state:
                    del st.session_state['stock_list_loaded']
                filter_path = os.path.join(workfile_dir, "duoyinzi_filter.json")
                if os.path.exists(filter_path):
                    try:
                        os.remove(filter_path)
                        st.success("✅ 已删除筛选条件文件 workfile/duoyinzi_filter.json")
                    except Exception as e:
                        st.error(f"删除筛选条件失败: {e}")
                st.rerun()
        
        with col_btn_save:
            if st.button("💾 保存筛选条件", key="save_filter_btn"):
                filter_data = {
                    "use_concept_pool": use_concept_pool,
                    "use_tdx_blocks": use_tdx_blocks,
                    "use_full_market": use_full_market,
                    "enabled_factors": enabled_factors,
                    "factor_configs": factor_configs,
                    "period_weight_enabled": period_weight_enabled,
                    "weight_day": weight_day,
                    "weight_60m": weight_60m,
                    "weight_30m": weight_30m
                }
                filter_path = os.path.join(workfile_dir, "duoyinzi_filter.json")
                with open(filter_path, 'w', encoding='utf-8') as f:
                    json.dump(filter_data, f, ensure_ascii=False, indent=2)
                st.success("✅ 筛选条件已保存到 workfile/duoyinzi_filter.json")
        
        with col_btn_calc:
            if st.button("📊 开始筛选", type="primary"):
                with st.spinner("正在筛选股票..."):
                    db_path = get_db_path()
                    indicator_service = IndicatorService()
                    
                    # 获取股票代码到名称的映射
                    stocklist_map = get_stocklist_map(db_path)
                    
                    # 收集股票池
                    stock_pool = pd.DataFrame()
                    
                    # 概念指数股票池
                    if use_concept_pool:
                        concept_stocks = indicator_service.get_concept_stocks()
                        if len(concept_stocks) > 0:
                            if '股票代码' in concept_stocks.columns:
                                concept_stocks = concept_stocks.rename(columns={'股票代码': 'code', '股票名称': 'name'})
                            elif '代码' in concept_stocks.columns:
                                concept_stocks = concept_stocks.rename(columns={'代码': 'code', '名称': 'name'})
                            stock_pool = pd.concat([stock_pool, concept_stocks], ignore_index=True)
                    
                    # 通达信板块股票池
                    if use_tdx_blocks and len(selected_blocks) > 0:
                        for block in selected_blocks:
                            try:
                                block_stocks = read_blk_file(block['pinyin'])
                                if block_stocks:
                                    df_block = pd.DataFrame({'code': block_stocks})
                                    stock_pool = pd.concat([stock_pool, df_block], ignore_index=True)
                            except Exception as e:
                                print(f"读取板块 {block['name']} 失败: {e}")
                    
                    # 全市场股票池
                    if use_full_market or len(stock_pool) == 0:
                        all_stocks = indicator_service.get_all_stocks()
                        if len(all_stocks) > 0:
                            stock_pool = pd.concat([stock_pool, all_stocks], ignore_index=True)
                    
                    # 确保stock_pool有code列
                    if len(stock_pool) > 0:
                        if 'code' not in stock_pool.columns:
                            st.warning("股票池数据格式不正确")
                            stock_pool = pd.DataFrame()
                        else:
                            # 去重
                            stock_pool = stock_pool.drop_duplicates(subset=['code'])
                            # 确保有name列，没有的从stocklist_map中关联
                            if 'name' not in stock_pool.columns:
                                stock_pool['name'] = ''
                            # 填充缺失的name
                            stock_pool['name'] = stock_pool.apply(
                                lambda row: stocklist_map.get(row['code'], row['name']) 
                                if pd.isna(row['name']) or row['name'] == '' 
                                else row['name'],
                                axis=1
                            )
                    
                    if len(stock_pool) == 0:
                        st.warning("未获取到股票池数据")
                    else:
                        # 筛选股票
                        df_result = indicator_service.filter_stocks(
                            stock_pool,
                            enabled_factors,
                            factor_configs,
                            selected_date
                        )
                        
                        if len(df_result) > 0:
                            df_result['代码'] = df_result['代码'].astype(str)
                            st.session_state['result_data'] = df_result
                            st.session_state['calculate_scores'] = True
                            st.session_state['enabled_factors'] = enabled_factors
                            st.session_state['factor_configs'] = factor_configs
                            st.success(f"✅ 筛选完成，找到 {len(df_result)} 只股票")
                        else:
                            st.warning("未找到符合条件的股票")
                            st.session_state['calculate_scores'] = True
                            # 创建空的结果DataFrame
                            df_empty = pd.DataFrame(columns=['代码', '名称', '总分'])
                            st.session_state['result_data'] = df_empty
    
    with col2:
        st.markdown("### 📊 选股列表")
        
        if st.session_state.get('calculate_scores', False):
            if 'result_data' not in st.session_state:
                indicator_service = IndicatorService()
                # 获取少量示例数据
                sample_stocks = indicator_service.get_all_stocks().head(4)
                if len(sample_stocks) > 0:
                    sample_data = []
                    for _, stock in sample_stocks.iterrows():
                        sample_data.append({
                            "代码": stock['code'],
                            "名称": stock['name'],
                            "总分": ""
                        })
                    df_result = pd.DataFrame(sample_data)
                else:
                    sample_data = [
                        {"代码": "600000", "名称": "浦发银行", "总分": ""},
                        {"代码": "000001", "名称": "平安银行", "总分": ""},
                    ]
                    df_result = pd.DataFrame(sample_data)
                df_result['代码'] = df_result['代码'].astype(str)
                st.session_state['result_data'] = df_result
        
        if 'result_data' in st.session_state:
            df = st.session_state['result_data']
            df['代码'] = df['代码'].astype(str)
            st.dataframe(df, use_container_width=True, hide_index=True)
            
            st.divider()
            st.markdown("### 📥 操作")
            
            col_btn1, col_btn2, col_btn3, col_btn4 = st.columns(4)
            
            with col_btn1:
                if st.button("🔄 重置列表"):
                    st.session_state['calculate_scores'] = False
                    if 'result_data' in st.session_state:
                        del st.session_state['result_data']
                    if 'stock_list_loaded' in st.session_state:
                        del st.session_state['stock_list_loaded']
                    stock_list_path = os.path.join(workfile_dir, "duoyinzi_stock_list.csv")
                    if os.path.exists(stock_list_path):
                        try:
                            os.remove(stock_list_path)
                            st.success("✅ 股票列表文件已删除")
                        except Exception as e:
                            st.error(f"删除股票列表失败: {e}")
                    st.rerun()
            
            with col_btn2:
                if st.button("💾 保存结果"):
                    result_path = os.path.join(workfile_dir, "duoyinzi_stock_list.csv")
                    df.to_csv(result_path, index=False, encoding='utf-8-sig')
                    st.success("✅ 结果已保存到 workfile/duoyinzi_stock_list.csv")
            
            with col_btn3:
                if st.button("📄 导出 CSV"):
                    csv = df.to_csv(index=False, encoding='utf-8-sig')
                    st.download_button(
                        label="⬇️ 下载 CSV",
                        data=csv,
                        file_name=f"duoyinzi_stock_list_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        mime="text/csv"
                    )
            
            with col_btn4:
                if st.button("📂 导入通达信板块"):
                    st.session_state['show_tdx_import'] = True
            
            if st.session_state.get('show_tdx_import', False):
                st.markdown("---")
                st.markdown("### 📂 通达信板块选择")
                
                block_search = st.text_input("输入板块名称搜索", placeholder="输入板块名称...", key="result_block_search")
                
                try:
                    blocks = read_blocknew_cfg()
                    
                    if block_search:
                        matched = [b for b in blocks if block_search.lower() in b['name'].lower()]
                        if matched:
                            st.markdown("#### 匹配的板块")
                            for block in matched:
                                if st.button(f"选择: {block['name']}", key=f"select_res_block_{block['name']}"):
                                    st.session_state['selected_result_block'] = block
                                    st.session_state['show_result_confirm'] = True
                        else:
                            st.warning("未找到匹配板块")
                    else:
                        st.markdown("#### 板块列表")
                        block_names = [b['name'] for b in blocks]
                        selected_block_name = st.selectbox("选择板块", ["-- 请选择 --"] + block_names, key="result_block_select")
                        
                        if selected_block_name != "-- 请选择 --":
                            for block in blocks:
                                if block['name'] == selected_block_name:
                                    if st.button(f"确认选择: {block['name']}", key="confirm_result_block"):
                                        st.session_state['selected_result_block'] = block
                                        st.session_state['show_result_confirm'] = True
                    
                    if st.session_state.get('show_result_confirm', False) and 'selected_result_block' in st.session_state:
                        selected_block = st.session_state['selected_result_block']
                        st.markdown("---")
                        st.warning(f"⚠️ 确认将 {len(df)} 只股票导入到板块: {selected_block['name']}")
                        
                        col_confirm1, col_confirm2 = st.columns(2)
                        with col_confirm1:
                            if st.button("✅ 确认导入", key="confirm_result_import_btn"):
                                codes = df['代码'].tolist()
                                try:
                                    write_blk_file(selected_block['pinyin'], codes)
                                    st.success(f"✅ 成功导入 {len(codes)} 只股票到板块: {selected_block['name']}")
                                    st.session_state['show_tdx_import'] = False
                                    st.session_state['show_result_confirm'] = False
                                except Exception as e:
                                    st.error(f"导入失败: {e}")
                        with col_confirm2:
                            if st.button("❌ 取消", key="cancel_result_import_btn"):
                                st.session_state['show_result_confirm'] = False
                
                except Exception as e:
                    st.error(f"读取板块配置失败: {e}")
        else:
            st.info("💡 选择股票池和因子后点击「开始筛选」按钮开始筛选")
