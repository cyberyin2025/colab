"""
===========================================================================
基本面选股需求文档
===========================================================================

一、需求概述
---------------------------------------------------------------------------
本模块在原有基本面选股基础上，新增段氏比例计算功能，作为核心筛选指标。
段氏比例 = 修正 PE / 年化 ROE，比值越低，估值性价比越高。

参考方案：https://www.doubao.com/thread/wbff054dea7e2fb35

二、现有基本面选股逻辑（base_pool.py）
---------------------------------------------------------------------------
当前功能：
  1. 池类型选择：全市场 / 沪深300 / 自定义池1 / 自定义池2
  2. 筛选条件：
     - 市值范围（亿）：100-2000
     - ROE > 10%（复选框）
  3. 操作按钮：加载池 / 新增标的 / 删除标的
  4. 结果区：显示代码 / 名称 / 所属行业 / 市值 / ROE / 操作

三、核心指标计算逻辑（新增）
---------------------------------------------------------------------------
统一数据口径：最近一期季报

3.1 修正 PE 计算
---------------------------------------------------------------------------
公式：修正 PE = 有效市值 / 最近4个季度净利润总和（TTM）
  - 有效市值 = 总市值 - 现金类资产
  - 现金类资产 = 货币资金 + 交易性金融资产 + 3个月内到期的定期存款
  - 说明：剔除应收、存货、固定资产等非现金类资产

3.2 年化 ROE 计算
---------------------------------------------------------------------------
公式：年化 ROE = 最新季报 ROE × 年化系数
年化系数（系统自动识别季报类型）：
  - 一季报（1季度）：×4/1 = ×4
  - 半年报（2季度）：×4/2 = ×2
  - 三季报（3季度）：×4/3 ≈ ×1.333
  - 年报（4季度）：×4/4 = ×1

3.3 段氏比例（核心指标）
---------------------------------------------------------------------------
公式：段氏比例 = 修正 PE / 年化 ROE
说明：比值越低，估值性价比越高，默认阈值 ≤ 1.5

3.4 异常值处理
---------------------------------------------------------------------------
  - 若年化 ROE ≤ 0（亏损），直接剔除
  - 若修正 PE ≤ 0（有效市值为负），直接剔除
  - 段氏比例 ＞5 时，默认归为高估值，可手动放宽阈值

四、完整筛选因子列表
---------------------------------------------------------------------------
【1. 营收 & 盈利增长】
  - 单季度营收同比增长率
    * 作用：衡量主营业务增长性
    * 默认值：≥10%
    * 配置范围：-50% ~ 200%（步长5%）
    * 计算公式：(本季度营收 - 上季度营收) / 上季度营收 ×100%
  - 净利润同比增长率
    * 作用：衡量盈利增长性
    * 默认值：≥10%
    * 配置范围：-50% ~ 200%（步长5%）
    * 计算公式：(本季度净利润 - 上季度净利润) / 上季度净利润 ×100%

【2. 段氏比例指标】
  - 段氏比例
    * 作用：估值性价比核心指标
    * 默认值：≤1.5
    * 配置范围：0 ~ 5（步长0.1）
    * 计算公式：修正 PE / 年化 ROE（比值越低越好）

【3. 估值 & 现金流】
  - 市盈率（PE）
    * 作用：市值/净利润，衡量盈利估值
    * 默认值：≤50
    * 配置范围：0 ~ 200（步长1）
    * 计算公式：总市值 / 净利润
  - 市销率（PS）
    * 作用：市值/营收，衡量营收估值
    * 默认值：≤5
    * 配置范围：0 ~ 20（步长0.1）
    * 计算公式：总市值 / 最近4个季度营收总和（TTM）
  - 每股经营现金流
    * 作用：验证盈利真实性
    * 默认值：≥0.1元
    * 配置范围：-1 ~ 5元（步长0.01）
    * 计算公式：经营活动现金流量净额 / 总股本（最新季报）

【4. 规模 & 资产质量】
  - 总市值
    * 作用：限定标的体量
    * 默认值：100亿 ~ 1000亿
    * 配置选项：
      - 最小值：0/50/100/200/500亿（下拉）
      - 最大值：500/1000/2000/5000/10000亿（下拉）
    * 数据：最新交易日总市值
  - 商誉 / 净资产
    * 作用：规避商誉减值风险
    * 默认值：≤10%
    * 配置范围：0% ~ 50%（步长1%）
    * 计算公式：商誉总额 / 归属于母公司净资产 ×100%
  - 资产负债率
    * 作用：控制财务风险
    * 默认值：≤60%
    * 配置范围：0% ~ 100%（步长1%）
    * 计算公式：总负债 / 总资产 ×100%

===========================================================================
"""
import streamlit as st
import pandas as pd
import sys
import os
import duckdb
import json
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(os.path.dirname(current_dir))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from shared.tdxdata.db_config import get_db_path
from shared.tdxdata.blk.getblk_stock import read_blocknew_cfg, write_blk_file, read_blk_file

workfile_dir = os.path.join(current_dir, "workfile")
if not os.path.exists(workfile_dir):
    os.makedirs(workfile_dir)


def load_fin_filter_config():
    """加载基本面选股配置"""
    filter_path = os.path.join(workfile_dir, "fin_filter.json")
    if os.path.exists(filter_path):
        try:
            with open(filter_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"加载基本面选股配置失败: {e}")
    return None


def get_default_fin_config():
    """获取默认配置"""
    return {
        "use_concept_pool": False,
        "use_tdx_blocks": False,
        "use_full_market": True,
        "enabled_factors": {
            "group1": True,
            "group2": True,
            "group3": True,
            "group4": True
        },
        "factor_configs": {
            "group1": {
                "min_rev_growth": 10,
                "min_profit_growth": 10
            },
            "group2": {
                "max_duan_ratio": 1.5,
                "exclude_loss": True,
                "exclude_negative_pe": True
            },
            "group3": {
                "max_pe": 50,
                "max_ps": 5,
                "min_ocfps": 0.1
            },
            "group4": {
                "min_mv": 100,
                "max_mv": 1000,
                "max_goodwill": 10,
                "max_asset_liab": 60
            }
        }
    }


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


def get_latest_finance_data(db_path):
    """获取最新一期财务数据（智能选择：如果最新日期数据太少，回退到上一个完整报告期）"""
    with duckdb.connect(db_path) as conn:
        try:
            df = conn.execute("""
                SELECT * 
                FROM FIN_BASIC
            """).df()
            
            if len(df) > 0:
                # 先按报告日期分组统计数量
                report_date_counts = df['report_date'].value_counts().sort_index(ascending=False)
                
                # 找到数据量足够多的报告日期（至少1000条）
                selected_report_date = None
                for report_date, count in report_date_counts.items():
                    if count >= 1000:
                        selected_report_date = report_date
                        break
                
                # 如果没有找到，就用最新的（即使数据少）
                if selected_report_date is None:
                    selected_report_date = report_date_counts.index[0]
                
                # 筛选所选报告日期的数据
                df = df[df['report_date'] == selected_report_date].copy()
                
                print(f"使用报告日期: {selected_report_date}, 数据量: {len(df)}")
            
            return df
        except Exception as e:
            print(f"获取财务数据失败: {e}")
            return pd.DataFrame()


def get_latest_guben_data(db_path):
    """获取最新股本数据（智能选择：如果最新日期数据太少，回退到上一个完整报告期）"""
    with duckdb.connect(db_path) as conn:
        try:
            df = conn.execute("""
                SELECT code, report_date, 总股本
                FROM FIN_guben
            """).df()
            
            if len(df) > 0:
                # 先按报告日期分组统计数量
                report_date_counts = df['report_date'].value_counts().sort_index(ascending=False)
                
                # 找到数据量足够多的报告日期（至少1000条）
                selected_report_date = None
                for report_date, count in report_date_counts.items():
                    if count >= 1000:
                        selected_report_date = report_date
                        break
                
                # 如果没有找到，就用最新的（即使数据少）
                if selected_report_date is None:
                    selected_report_date = report_date_counts.index[0]
                
                # 筛选所选报告日期的数据
                df = df[df['report_date'] == selected_report_date].copy()
                
                print(f"股本数据使用报告日期: {selected_report_date}, 数据量: {len(df)}")
            
            return df.set_index('code')['总股本'].to_dict()
        except Exception as e:
            print(f"获取股本数据失败: {e}")
            print(f"错误详情: {str(e)}")
            return {}


def get_stock_market_cap(db_path, trade_date):
    """获取股票市值数据"""
    guben_dict = get_latest_guben_data(db_path)
    
    with duckdb.connect(db_path) as conn:
        try:
            df = conn.execute("""
                SELECT 
                    SUBSTR(code, 3) as code,
                    close
                FROM kline_daily
                WHERE trade_date = ?
            """, [trade_date]).df()
            
            market_cap_dict = {}
            for _, row in df.iterrows():
                code = row['code']
                close = row['close']
                total_shares = guben_dict.get(code, 0)
                if total_shares > 0:
                    market_cap_dict[code] = close * total_shares
            
            return market_cap_dict
        except Exception as e:
            print(f"获取市值数据失败: {e}")
            return {}


def get_report_quarter(report_date):
    """根据报告日期判断季度类型"""
    if pd.isna(report_date):
        return 4
    month = report_date.month
    if month == 3:
        return 1
    elif month == 6:
        return 2
    elif month == 9:
        return 3
    else:
        return 4


def calculate_annualized_coefficient(quarter):
    """计算年化系数"""
    if quarter == 1:
        return 4.0
    elif quarter == 2:
        return 2.0
    elif quarter == 3:
        return 4.0 / 3.0
    else:
        return 1.0


def calculate_finance_indicators(finance_df, market_cap_dict, stocklist_map):
    """计算财务指标"""
    results = []
    
    for _, row in finance_df.iterrows():
        code = row['code']
        name = stocklist_map.get(code, '')
        
        market_cap = market_cap_dict.get(code, 0)
        
        cash_assets = row.get('货币资金', 0) + row.get('交易性金融资产', 0)
        
        effective_market_cap = market_cap - cash_assets
        
        net_profit = row.get('五_净利润', 0)
        revenue = row.get('其中_营业收入', 0)
        
        report_date_str = row.get('report_date')
        if pd.notna(report_date_str):
            try:
                report_date = pd.to_datetime(str(report_date_str), format='%Y%m%d')
            except:
                report_date = pd.to_datetime(str(report_date_str))
        else:
            report_date = pd.NaT
        
        quarter = get_report_quarter(report_date)
        annualized_coeff = calculate_annualized_coefficient(quarter)
        
        roe = row.get('净资产收益率', 0)
        annualized_roe = roe * annualized_coeff
        
        if net_profit > 0 and effective_market_cap > 0:
            adjusted_pe = effective_market_cap / net_profit
        else:
            adjusted_pe = None
        
        pe = market_cap / net_profit if net_profit > 0 else None
        
        if annualized_roe > 0 and adjusted_pe is not None:
            duan_ratio = adjusted_pe / annualized_roe
        else:
            duan_ratio = None
        
        revenue_growth = row.get('营业收入增长率', 0)
        profit_growth = row.get('净利润增长率', 0)
        goodwill_to_net_assets = (row.get('商誉', 0) / row.get('所有者权益_或股东权益_合计', 1)) * 100 if row.get('所有者权益_或股东权益_合计', 0) > 0 else 0
        asset_liability_ratio = row.get('资产负债率__percent_', 0)
        ps_ratio = (market_cap / revenue) if revenue > 0 else None
        operating_cash_flow_per_share = row.get('每股经营性现金流_元_', 0)
        
        results.append({
            '代码': code,
            '名称': name,
            '总市值(亿)': round(market_cap / 100000000, 2) if market_cap > 0 else None,
            '现金类资产(亿)': round(cash_assets / 100000000, 2),
            '有效市值(亿)': round(effective_market_cap / 100000000, 2) if market_cap > 0 else None,
            '市盈率(PE)': round(pe, 2) if pe is not None else None,
            '修正PE': round(adjusted_pe, 2) if adjusted_pe is not None else None,
            'ROE(%)': round(roe, 2),
            '季度类型': ['年报', '一季报', '半年报', '三季报'][quarter-1],
            '年化系数': round(annualized_coeff, 3),
            '年化ROE(%)': round(annualized_roe, 2),
            '段氏比例': round(duan_ratio, 2) if duan_ratio is not None else None,
            '营收增长率(%)': round(revenue_growth, 2),
            '净利润增长率(%)': round(profit_growth, 2),
            '商誉/净资产(%)': round(goodwill_to_net_assets, 2),
            '资产负债率(%)': round(asset_liability_ratio, 2),
            '市销率(PS)': round(ps_ratio, 2) if ps_ratio is not None else None,
            '每股经营现金流(元)': round(operating_cash_flow_per_share, 2),
            '报告日期': report_date.strftime('%Y-%m-%d') if pd.notna(report_date) else None
        })
    
    return pd.DataFrame(results)


def filter_stocks(df, filter_params, enabled_factors):
    """根据筛选条件过滤股票"""
    df_filtered = df.copy()
    
    if enabled_factors.get('group2', True):
        if filter_params.get('group2', {}).get('exclude_loss', True):
            df_filtered = df_filtered[df_filtered['年化ROE(%)'] > 0]
        
        if filter_params.get('group2', {}).get('exclude_negative_pe', True):
            df_filtered = df_filtered[df_filtered['修正PE'].notna() & (df_filtered['修正PE'] > 0)]
    
    if enabled_factors.get('group4', True):
        min_mv = filter_params.get('group4', {}).get('min_mv', 100)
        max_mv = filter_params.get('group4', {}).get('max_mv', 1000)
        df_filtered = df_filtered[
            df_filtered['总市值(亿)'].notna() & 
            (df_filtered['总市值(亿)'] >= min_mv) & 
            (df_filtered['总市值(亿)'] <= max_mv)
        ]
    
    if enabled_factors.get('group1', True):
        min_rev_growth = filter_params.get('group1', {}).get('min_rev_growth', 10)
        df_filtered = df_filtered[df_filtered['营收增长率(%)'] >= min_rev_growth]
        
        min_profit_growth = filter_params.get('group1', {}).get('min_profit_growth', 10)
        df_filtered = df_filtered[df_filtered['净利润增长率(%)'] >= min_profit_growth]
    
    if enabled_factors.get('group4', True):
        max_goodwill = filter_params.get('group4', {}).get('max_goodwill', 10)
        df_filtered = df_filtered[df_filtered['商誉/净资产(%)'] <= max_goodwill]
        
        max_asset_liab = filter_params.get('group4', {}).get('max_asset_liab', 60)
        df_filtered = df_filtered[df_filtered['资产负债率(%)'] <= max_asset_liab]
    
    if enabled_factors.get('group3', True):
        max_pe = filter_params.get('group3', {}).get('max_pe', 50)
        df_filtered = df_filtered[df_filtered['市盈率(PE)'].notna() & (df_filtered['市盈率(PE)'] <= max_pe)]
        
        max_ps = filter_params.get('group3', {}).get('max_ps', 5)
        df_filtered = df_filtered[df_filtered['市销率(PS)'].notna() & (df_filtered['市销率(PS)'] <= max_ps)]
        
        min_ocfps = filter_params.get('group3', {}).get('min_ocfps', 0.1)
        df_filtered = df_filtered[df_filtered['每股经营现金流(元)'] >= min_ocfps]
    
    if enabled_factors.get('group2', True):
        max_duan_ratio = filter_params.get('group2', {}).get('max_duan_ratio', 1.5)
        df_filtered = df_filtered[df_filtered['段氏比例'].notna() & (df_filtered['段氏比例'] <= max_duan_ratio)]
    
    return df_filtered


def show_jichuchi():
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
    
    st.header("📊 盘后分析 - 基本面选股")
    
    db_path = get_db_path()
    
    latest_trade_date = get_latest_trade_date()
    if not latest_trade_date:
        latest_trade_date = datetime.now().date()
    
    saved_config = load_fin_filter_config()
    default_config = get_default_fin_config()
    config = saved_config if saved_config else default_config
    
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
                block_search = st.text_input("搜索板块", placeholder="输入板块名称搜索...", key="basepool_block_search")
                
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
                        if st.checkbox(f"📁 {block['name']}", key=f"basepool_block_{block['name']}"):
                            selected_blocks.append(block)
                
                if len(selected_blocks) > 0:
                    st.info(f"已选择 {len(selected_blocks)} 个板块")
            except Exception as e:
                st.error(f"读取通达信板块失败: {e}")
        
        use_full_market = st.checkbox("使用全市场股票池", value=config.get("use_full_market", True))
        
        st.divider()
        
        st.markdown("### 🔧 筛选条件")
        
        enabled_factors = config.get("enabled_factors", {})
        factor_configs = config.get("factor_configs", {})
        
        with st.expander("📈 1. 营收 & 盈利增长", expanded=True):
            group1_enabled = st.checkbox("启用此组", value=enabled_factors.get("group1", True), key="group1_enabled")
            
            if group1_enabled:
                group1_config = factor_configs.get("group1", {})
                min_rev_growth = st.slider("营收增长率 ≥ (%)", -50, 200, group1_config.get("min_rev_growth", 10), step=5, key="min_rev_growth")
                min_profit_growth = st.slider("净利润增长率 ≥ (%)", -50, 200, group1_config.get("min_profit_growth", 10), step=5, key="min_profit_growth")
        
        with st.expander("📊 2. 段氏比例指标", expanded=True):
            group2_enabled = st.checkbox("启用此组", value=enabled_factors.get("group2", True), key="group2_enabled")
            
            if group2_enabled:
                group2_config = factor_configs.get("group2", {})
                max_duan_ratio = st.slider("段氏比例 ≤", 0.0, 5.0, group2_config.get("max_duan_ratio", 1.5), step=0.1, key="max_duan_ratio")
                exclude_loss = st.checkbox("剔除亏损股（年化ROE≤0）", value=group2_config.get("exclude_loss", True), key="exclude_loss")
                exclude_negative_pe = st.checkbox("剔除负PE股（修正PE≤0）", value=group2_config.get("exclude_negative_pe", True), key="exclude_negative_pe")
        
        with st.expander("💰 3. 估值 & 现金流", expanded=True):
            group3_enabled = st.checkbox("启用此组", value=enabled_factors.get("group3", True), key="group3_enabled")
            
            if group3_enabled:
                group3_config = factor_configs.get("group3", {})
                max_pe = st.slider("市盈率(PE) ≤", 0, 200, group3_config.get("max_pe", 50), step=1, key="max_pe")
                max_ps = st.slider("市销率(PS) ≤", 0.0, 20.0, group3_config.get("max_ps", 5.0), step=0.1, key="max_ps")
                min_ocfps = st.slider("每股经营现金流 ≥ (元)", -1.0, 5.0, group3_config.get("min_ocfps", 0.1), step=0.01, key="min_ocfps")
        
        with st.expander("🏦 4. 规模 & 资产质量", expanded=True):
            group4_enabled = st.checkbox("启用此组", value=enabled_factors.get("group4", True), key="group4_enabled")
            
            if group4_enabled:
                group4_config = factor_configs.get("group4", {})
                min_mv_options = [0, 50, 100, 200, 500]
                max_mv_options = [500, 1000, 2000, 5000, 10000]
                min_mv_idx = min_mv_options.index(group4_config.get("min_mv", 100)) if group4_config.get("min_mv", 100) in min_mv_options else 2
                max_mv_idx = max_mv_options.index(group4_config.get("max_mv", 1000)) if group4_config.get("max_mv", 1000) in max_mv_options else 1
                min_mv = st.selectbox("总市值最小值（亿）", min_mv_options, index=min_mv_idx, key="min_mv")
                max_mv = st.selectbox("总市值最大值（亿）", max_mv_options, index=max_mv_idx, key="max_mv")
                max_goodwill = st.slider("商誉/净资产 ≤ (%)", 0, 50, group4_config.get("max_goodwill", 10), step=1, key="max_goodwill")
                max_asset_liab = st.slider("资产负债率 ≤ (%)", 0, 100, group4_config.get("max_asset_liab", 60), step=1, key="max_asset_liab")
        
        st.divider()
        
        col_btn_reset_filter, col_btn_save, col_btn_calc = st.columns(3)
        
        with col_btn_reset_filter:
            if st.button("🔄 重置筛选条件"):
                filter_path = os.path.join(workfile_dir, "fin_filter.json")
                if os.path.exists(filter_path):
                    try:
                        os.remove(filter_path)
                        st.success("✅ 已删除筛选条件文件 workfile/fin_filter.json")
                    except Exception as e:
                        st.error(f"删除筛选条件失败: {e}")
                for key in ['basepool_result', 'basepool_all_data', 'basepool_filtered']:
                    if key in st.session_state:
                        del st.session_state[key]
                st.rerun()
        
        with col_btn_save:
            if st.button("💾 保存筛选条件", key="save_fin_filter_btn"):
                current_enabled_factors = {
                    "group1": group1_enabled if 'group1_enabled' in locals() else True,
                    "group2": group2_enabled if 'group2_enabled' in locals() else True,
                    "group3": group3_enabled if 'group3_enabled' in locals() else True,
                    "group4": group4_enabled if 'group4_enabled' in locals() else True
                }
                
                current_factor_configs = {
                    "group1": {
                        "min_rev_growth": min_rev_growth if 'min_rev_growth' in locals() else 10,
                        "min_profit_growth": min_profit_growth if 'min_profit_growth' in locals() else 10
                    },
                    "group2": {
                        "max_duan_ratio": max_duan_ratio if 'max_duan_ratio' in locals() else 1.5,
                        "exclude_loss": exclude_loss if 'exclude_loss' in locals() else True,
                        "exclude_negative_pe": exclude_negative_pe if 'exclude_negative_pe' in locals() else True
                    },
                    "group3": {
                        "max_pe": max_pe if 'max_pe' in locals() else 50,
                        "max_ps": max_ps if 'max_ps' in locals() else 5.0,
                        "min_ocfps": min_ocfps if 'min_ocfps' in locals() else 0.1
                    },
                    "group4": {
                        "min_mv": min_mv if 'min_mv' in locals() else 100,
                        "max_mv": max_mv if 'max_mv' in locals() else 1000,
                        "max_goodwill": max_goodwill if 'max_goodwill' in locals() else 10,
                        "max_asset_liab": max_asset_liab if 'max_asset_liab' in locals() else 60
                    }
                }
                
                filter_data = {
                    "use_concept_pool": use_concept_pool,
                    "use_tdx_blocks": use_tdx_blocks,
                    "use_full_market": use_full_market,
                    "enabled_factors": current_enabled_factors,
                    "factor_configs": current_factor_configs
                }
                
                filter_path = os.path.join(workfile_dir, "fin_filter.json")
                with open(filter_path, 'w', encoding='utf-8') as f:
                    json.dump(filter_data, f, ensure_ascii=False, indent=2)
                st.success("✅ 筛选条件已保存到 workfile/fin_filter.json")
        
        with col_btn_calc:
            if st.button("📊 开始筛选", type="primary"):
                with st.spinner("正在加载数据并计算..."):
                    stocklist_map = get_stocklist_map(db_path)
                    
                    stock_pool = set()
                    
                    if use_concept_pool:
                        concept_stock_path = os.path.join(workfile_dir, "concept_stock_list.csv")
                        if os.path.exists(concept_stock_path):
                            try:
                                df_concept = pd.read_csv(concept_stock_path, encoding='utf-8-sig', dtype={'代码': str})
                                if '代码' in df_concept.columns:
                                    stock_pool.update(df_concept['代码'].tolist())
                            except Exception as e:
                                print(f"加载概念股票池失败: {e}")
                    
                    if use_tdx_blocks and len(selected_blocks) > 0:
                        for block in selected_blocks:
                            try:
                                block_stocks = read_blk_file(block['pinyin'])
                                if block_stocks:
                                    stock_pool.update(block_stocks)
                            except Exception as e:
                                print(f"读取板块 {block['name']} 失败: {e}")
                    
                    if use_full_market or len(stock_pool) == 0:
                        all_stocks = list(stocklist_map.keys())
                        stock_pool.update(all_stocks)
                    
                    st.info(f"📊 股票池规模: {len(stock_pool)} 只股票")
                    
                    finance_df = get_latest_finance_data(db_path)
                    st.info(f"📊 获取到 {len(finance_df)} 只股票的财务数据")
                    
                    market_cap_dict = get_stock_market_cap(db_path, latest_trade_date)
                    st.info(f"📊 获取到 {len(market_cap_dict)} 只股票的市值数据")
                    
                    if len(finance_df) > 0:
                        df_result = calculate_finance_indicators(finance_df, market_cap_dict, stocklist_map)
                        
                        if len(stock_pool) > 0:
                            df_result = df_result[df_result['代码'].isin(stock_pool)]
                        
                        current_enabled_factors = {
                            "group1": group1_enabled if 'group1_enabled' in locals() else True,
                            "group2": group2_enabled if 'group2_enabled' in locals() else True,
                            "group3": group3_enabled if 'group3_enabled' in locals() else True,
                            "group4": group4_enabled if 'group4_enabled' in locals() else True
                        }
                        
                        current_factor_configs = {
                            "group1": {
                                "min_rev_growth": min_rev_growth if 'min_rev_growth' in locals() else 10,
                                "min_profit_growth": min_profit_growth if 'min_profit_growth' in locals() else 10
                            },
                            "group2": {
                                "max_duan_ratio": max_duan_ratio if 'max_duan_ratio' in locals() else 1.5,
                                "exclude_loss": exclude_loss if 'exclude_loss' in locals() else True,
                                "exclude_negative_pe": exclude_negative_pe if 'exclude_negative_pe' in locals() else True
                            },
                            "group3": {
                                "max_pe": max_pe if 'max_pe' in locals() else 50,
                                "max_ps": max_ps if 'max_ps' in locals() else 5.0,
                                "min_ocfps": min_ocfps if 'min_ocfps' in locals() else 0.1
                            },
                            "group4": {
                                "min_mv": min_mv if 'min_mv' in locals() else 100,
                                "max_mv": max_mv if 'max_mv' in locals() else 1000,
                                "max_goodwill": max_goodwill if 'max_goodwill' in locals() else 10,
                                "max_asset_liab": max_asset_liab if 'max_asset_liab' in locals() else 60
                            }
                        }
                        
                        df_filtered = filter_stocks(df_result, current_factor_configs, current_enabled_factors)
                        
                        df_filtered['代码'] = df_filtered['代码'].astype(str)
                        st.session_state['basepool_result'] = df_filtered
                        st.session_state['basepool_all_data'] = df_result
                        st.session_state['basepool_filtered'] = True
                        
                        st.success(f"✅ 筛选完成，找到 {len(df_filtered)} 只符合条件的股票")
                    else:
                        st.warning("未获取到财务数据")
        
        with col2:
            st.markdown("### 📊 选股结果")
            
            if st.session_state.get('basepool_filtered', False) and 'basepool_result' in st.session_state:
                df = st.session_state['basepool_result']
                
                display_cols = [
                    '代码', '名称', '总市值(亿)', '段氏比例', '市盈率(PE)', '修正PE', 
                    '年化ROE(%)', '营收增长率(%)', '净利润增长率(%)',
                    '资产负债率(%)', '市销率(PS)'
                ]
                
                available_cols = [col for col in display_cols if col in df.columns]
                df_display = df[available_cols]
                
                st.dataframe(df_display, use_container_width=True, hide_index=True)
                
                st.divider()
                st.markdown("### 📊 统计信息")
                
                col_stat1, col_stat2, col_stat3, col_stat4 = st.columns(4)
                
                with col_stat1:
                    st.metric("符合条件股票数", len(df))
                
                with col_stat2:
                    avg_duan = df['段氏比例'].mean() if '段氏比例' in df.columns else 0
                    st.metric("平均段氏比例", f"{avg_duan:.2f}")
                
                with col_stat3:
                    avg_mv = df['总市值(亿)'].mean() if '总市值(亿)' in df.columns else 0
                    st.metric("平均市值(亿)", f"{avg_mv:.1f}")
                
                with col_stat4:
                    avg_roe = df['年化ROE(%)'].mean() if '年化ROE(%)' in df.columns else 0
                    st.metric("平均年化ROE(%)", f"{avg_roe:.1f}")
                
                st.divider()
                st.markdown("### 📥 操作")
                
                col_btn1, col_btn2, col_btn3, col_btn4 = st.columns(4)
                
                with col_btn1:
                    if st.button("📄 导出 CSV"):
                        csv = df.to_csv(index=False, encoding='utf-8-sig')
                        st.download_button(
                            label="⬇️ 下载 CSV",
                            data=csv,
                            file_name=f"basepool_selection_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                            mime="text/csv"
                        )
                
                with col_btn2:
                    if st.button("💾 保存结果"):
                        result_path = os.path.join(workfile_dir, "basepool_stock_list.csv")
                        df.to_csv(result_path, index=False, encoding='utf-8-sig')
                        st.success("✅ 结果已保存到 workfile/basepool_stock_list.csv")
                
                with col_btn3:
                    if st.button("📂 导入通达信板块"):
                        st.session_state['show_basepool_tdx_import'] = True
                
                with col_btn4:
                    if st.button("📋 查看详细数据"):
                        st.session_state['show_basepool_detail'] = True
                
                if st.session_state.get('show_basepool_detail', False):
                    st.markdown("---")
                    st.markdown("### 📋 详细数据（包含全部字段）")
                    st.dataframe(df, use_container_width=True, hide_index=True)
                    if st.button("关闭详细数据"):
                        st.session_state['show_basepool_detail'] = False
                
                if st.session_state.get('show_basepool_tdx_import', False):
                    st.markdown("---")
                    st.markdown("### 📂 通达信板块选择")
                    
                    block_search = st.text_input("输入板块名称搜索", placeholder="输入板块名称...", key="basepool_result_block_search")
                    
                    try:
                        blocks = read_blocknew_cfg()
                        
                        if block_search:
                            matched = [b for b in blocks if block_search.lower() in b['name'].lower()]
                            if matched:
                                st.markdown("#### 匹配的板块")
                                for block in matched:
                                    if st.button(f"选择: {block['name']}", key=f"basepool_select_res_block_{block['name']}"):
                                        st.session_state['basepool_selected_result_block'] = block
                                        st.session_state['basepool_show_result_confirm'] = True
                            else:
                                st.warning("未找到匹配板块")
                        else:
                            st.markdown("#### 板块列表")
                            block_names = [b['name'] for b in blocks]
                            selected_block_name = st.selectbox("选择板块", ["-- 请选择 --"] + block_names, key="basepool_result_block_select")
                            
                            if selected_block_name != "-- 请选择 --":
                                for block in blocks:
                                    if block['name'] == selected_block_name:
                                        if st.button(f"确认选择: {block['name']}", key="basepool_confirm_result_block"):
                                            st.session_state['basepool_selected_result_block'] = block
                                            st.session_state['basepool_show_result_confirm'] = True
                        
                        if st.session_state.get('basepool_show_result_confirm', False) and 'basepool_selected_result_block' in st.session_state:
                            selected_block = st.session_state['basepool_selected_result_block']
                            st.markdown("---")
                            st.warning(f"⚠️ 确认将 {len(df)} 只股票导入到板块: {selected_block['name']}")
                            
                            col_confirm1, col_confirm2 = st.columns(2)
                            with col_confirm1:
                                if st.button("✅ 确认导入", key="basepool_confirm_result_import_btn"):
                                    codes = df['代码'].tolist()
                                    try:
                                        write_blk_file(selected_block['pinyin'], codes)
                                        st.success(f"✅ 成功导入 {len(codes)} 只股票到板块: {selected_block['name']}")
                                        st.session_state['show_basepool_tdx_import'] = False
                                        st.session_state['basepool_show_result_confirm'] = False
                                    except Exception as e:
                                        st.error(f"导入失败: {e}")
                            with col_confirm2:
                                if st.button("❌ 取消", key="basepool_cancel_result_import_btn"):
                                    st.session_state['basepool_show_result_confirm'] = False
                    
                    except Exception as e:
                        st.error(f"读取板块配置失败: {e}")
                    
                    if st.button("关闭通达信导入", key="close_basepool_tdx_import"):
                        st.session_state['show_basepool_tdx_import'] = False
            else:
                st.info("💡 选择股票池和筛选条件后点击「开始筛选」按钮开始筛选")
