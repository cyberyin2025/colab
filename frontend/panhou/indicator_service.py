"""
指标计算服务类
"""
import sys
import os
import duckdb
import pandas as pd

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(os.path.dirname(current_dir))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from shared.tdxdata.db_config import get_db_path
from .indicator_persistence import IndicatorPersistence


class IndicatorService:
    """指标计算服务"""
    
    def __init__(self):
        self.db_path = get_db_path()
        self.persistence = IndicatorPersistence()
    
    def get_all_stocks(self):
        """获取所有股票列表"""
        with duckdb.connect(self.db_path) as conn:
            try:
                df = conn.execute("""
                    SELECT code, name 
                    FROM stocklist
                    ORDER BY code
                """).df()
                return df
            except Exception as e:
                print(f"获取股票列表失败: {e}")
                return pd.DataFrame()
    
    def get_concept_stocks(self):
        """从概念指数股票池读取股票"""
        concept_stock_path = os.path.join(current_dir, "workfile", "concept_stock_list.csv")
        if os.path.exists(concept_stock_path):
            try:
                df = pd.read_csv(concept_stock_path, encoding='utf-8-sig', dtype={'代码': str})
                return df
            except Exception as e:
                print(f"加载概念股票池失败: {e}")
        return pd.DataFrame()
    
    def check_volume_filters_from_db(self, myvol_data, config):
        """从数据库检查成交量筛选条件"""
        if myvol_data is None:
            return False
        
        volume = myvol_data['vvol']
        vol5 = myvol_data['vol5']
        vol60 = myvol_data['vol60']
        
        conditions = []
        if config.get('vol5_gt_vol60'):
            conditions.append(vol5 > vol60)
        if config.get('gt_vol5'):
            conditions.append(volume > vol5)
        if config.get('gt_vol60'):
            conditions.append(volume > vol60)
        threshold = config.get('threshold', 1.5)
        if vol5 > 0:
            conditions.append((volume / vol5) >= threshold)
        
        return all(conditions)
    
    def check_macd_filters_from_db(self, mymacd_data, config):
        """从数据库检查MACD筛选条件"""
        if mymacd_data is None:
            return False
        
        conditions = []
        if config.get('goldencross'):
            conditions.append(mymacd_data['signal'] == 1)
        if config.get('dif_gt0'):
            conditions.append(mymacd_data['dif'] > 0)
        if config.get('value_gt0'):
            conditions.append(mymacd_data['macd'] > 0)
        
        if not conditions:
            return True
        
        return all(conditions)
    
    def check_mat_filters_from_db(self, mat_data, config):
        """从数据库检查MAT筛选条件"""
        if mat_data is None:
            return False
        
        conditions = []
        if config.get('price_gt_fcma3'):
            conditions.append(mat_data['mat4'] > mat_data['fcma3'])
        if config.get('price_gt_fcma4'):
            conditions.append(mat_data['mat4'] > mat_data['fcma4'])
        if config.get('price_gt_fcma5'):
            conditions.append(mat_data['mat4'] > mat_data['fcma5'])
        
        if not conditions:
            return True
        
        return all(conditions)
    
    def check_volpos_filters_from_db(self, volpos_data, config):
        """从数据库检查volPOS筛选条件"""
        if volpos_data is None:
            return False
        
        threshold = config.get('bvsumrate', 50)
        return volpos_data['bvsumrate'] >= threshold
    
    def check_gblw_filters_from_db(self, gblw_data, config):
        """从数据库检查GBLW筛选条件"""
        if gblw_data is None:
            return False
        
        sumfc_threshold = config.get('sumfc', 'BENCH2')
        sumtype_threshold = config.get('sumtype', 2)
        sumdar = config.get('sumdar', '正')
        
        conditions = []
        
        if sumfc_threshold == 'BENCH1':
            conditions.append(gblw_data['SUMFC'] >= gblw_data['SUMBENCH1'])
        elif sumfc_threshold == 'BENCH2':
            conditions.append(gblw_data['SUMFC'] >= gblw_data['SUMBENCH2'])
        elif sumfc_threshold == 'BENCH3':
            conditions.append(gblw_data['SUMFC'] >= gblw_data['SUMBENCH3'])
        elif sumfc_threshold == 'BENCH4':
            conditions.append(gblw_data['SUMFC'] >= gblw_data['SUMBENCH4'])
        
        conditions.append(gblw_data['SUMTYPE'] >= sumtype_threshold)
        
        if sumdar == '正':
            conditions.append(gblw_data['SUMDIR'] > 0)
        else:
            conditions.append(gblw_data['SUMDIR'] < 0)
        
        return all(conditions)
    
    def filter_stocks(self, stock_pool, enabled_factors, factor_configs, trade_date, period: int = 5):
        """从数据库筛选股票"""
        results = []
        
        if len(stock_pool) == 0:
            return pd.DataFrame()
        
        codes = stock_pool['code'].tolist()
        
        myvol_df = pd.DataFrame()
        mymacd_df = pd.DataFrame()
        mat_df = pd.DataFrame()
        volpos_df = pd.DataFrame()
        gblw_df = pd.DataFrame()
        
        if '成交量' in enabled_factors:
            myvol_df = self.persistence.get_myvol_indicators_batch(codes, trade_date, period)
            myvol_df = myvol_df.set_index('code')
        
        if 'MACD' in enabled_factors:
            mymacd_df = self.persistence.get_mymacd_indicators_batch(codes, trade_date, period)
            mymacd_df = mymacd_df.set_index('code')
        
        if 'MAT' in enabled_factors:
            mat_df = self.persistence.get_mat_indicators_batch(codes, trade_date, period)
            mat_df = mat_df.set_index('code')
        
        if 'volPOS' in enabled_factors:
            volpos_df = self.persistence.get_volpos_indicators_batch(codes, trade_date, period)
            volpos_df = volpos_df.set_index('code')
        
        if 'GBLW' in enabled_factors:
            gblw_df = self.persistence.get_gblw_indicators_batch(codes, trade_date, period)
            gblw_df = gblw_df.set_index('code')
        
        for _, stock in stock_pool.iterrows():
            stock_code = stock['code']
            stock_name = stock['name']
            
            all_conditions = []
            score = 0
            
            if '成交量' in enabled_factors:
                vol_config = factor_configs.get('成交量', {})
                myvol_data = None
                if stock_code in myvol_df.index:
                    myvol_data = myvol_df.loc[stock_code]
                if myvol_data is not None:
                    vol_pass = self.check_volume_filters_from_db(myvol_data, vol_config)
                    all_conditions.append(vol_pass)
                    if vol_pass:
                        score += 1 * vol_config.get('weight', 1.0)
            
            if 'MACD' in enabled_factors:
                macd_config = factor_configs.get('MACD', {})
                mymacd_data = None
                if stock_code in mymacd_df.index:
                    mymacd_data = mymacd_df.loc[stock_code]
                if mymacd_data is not None:
                    macd_pass = self.check_macd_filters_from_db(mymacd_data, macd_config)
                    all_conditions.append(macd_pass)
                    if macd_pass:
                        score += 1 * macd_config.get('weight', 1.0)
            
            if 'MAT' in enabled_factors:
                mat_config = factor_configs.get('MAT', {})
                mat_data = None
                if stock_code in mat_df.index:
                    mat_data = mat_df.loc[stock_code]
                if mat_data is not None:
                    mat_pass = self.check_mat_filters_from_db(mat_data, mat_config)
                    all_conditions.append(mat_pass)
                    if mat_pass:
                        score += 1 * mat_config.get('weight', 1.0)
            
            if 'volPOS' in enabled_factors:
                volpos_config = factor_configs.get('volPOS', {})
                volpos_data = None
                if stock_code in volpos_df.index:
                    volpos_data = volpos_df.loc[stock_code]
                if volpos_data is not None:
                    volpos_pass = self.check_volpos_filters_from_db(volpos_data, volpos_config)
                    all_conditions.append(volpos_pass)
                    if volpos_pass:
                        score += 1 * volpos_config.get('weight', 1.0)
            
            if 'GBLW' in enabled_factors:
                gblw_config = factor_configs.get('GBLW', {})
                gblw_data = None
                if stock_code in gblw_df.index:
                    gblw_data = gblw_df.loc[stock_code]
                if gblw_data is not None:
                    gblw_pass = self.check_gblw_filters_from_db(gblw_data, gblw_config)
                    all_conditions.append(gblw_pass)
                    if gblw_pass:
                        score += 1 * gblw_config.get('weight', 1.0)
            
            if all(all_conditions):
                results.append({
                    '代码': stock_code,
                    '名称': stock_name,
                    '总分': score
                })
        
        return pd.DataFrame(results)
