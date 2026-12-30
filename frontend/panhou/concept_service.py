"""
概念指数数据服务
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


class ConceptIndexService:
    """概念指数数据服务"""
    
    def __init__(self):
        self.db_path = get_db_path()
    
    def get_concept_indices(self):
        """获取所有概念指数（zs_type='gn'）"""
        with duckdb.connect(self.db_path) as conn:
            try:
                df = conn.execute("""
                    SELECT market, zscode, zsname, zstype 
                    FROM tdxzs 
                    WHERE zstype = 'gn'
                    ORDER BY zscode
                """).df()
                return df
            except Exception as e:
                print(f"获取概念指数失败: {e}")
                return pd.DataFrame()
    
    def get_concept_index_data(self, market, code):
        """获取单个概念指数的日线数据"""
        with duckdb.connect(self.db_path) as conn:
            try:
                full_code = f'{market}{code}'
                df = conn.execute("""
                    SELECT * FROM kline_tdxzs_daily
                    WHERE code = ?
                    ORDER BY trade_date DESC
                    LIMIT 60
                """, [full_code]).df()
                return df
            except Exception as e:
                print(f"获取概念指数数据失败: {e}")
                return pd.DataFrame()
    
    def get_concept_component_stocks(self, concept_code):
        """获取概念指数的成分股"""
        with duckdb.connect(self.db_path) as conn:
            try:
                df = conn.execute("""
                    SELECT zscode, stockcode, zstype 
                    FROM tdxzs_stock
                    WHERE zscode = ?
                    ORDER BY stockcode
                """, [concept_code]).df()
                return df
            except Exception as e:
                print(f"获取成分股失败: {e}")
                return pd.DataFrame()
    
    def get_concept_component_stocks_detail(self, concept_code, trade_date=None):
        """获取概念指数成分股的详细数据（包括价格、涨幅等）"""
        with duckdb.connect(self.db_path) as conn:
            try:
                # 获取最新交易日
                if not trade_date:
                    df_latest = conn.execute("""
                        SELECT MAX(trade_date) as max_date 
                        FROM kline_daily
                    """).df()
                    if len(df_latest) > 0 and pd.notna(df_latest.iloc[0]['max_date']):
                        trade_date = df_latest.iloc[0]['max_date']
                
                if not trade_date:
                    return pd.DataFrame()
                
                # 获取成分股的详细数据（通过 JOIN 查询）
                # 先获取成分股和股票名称
                df_stocks = conn.execute("""
                    SELECT 
                        s.stockcode as 股票代码,
                        sl.name as 股票名称
                    FROM tdxzs_stock s
                    LEFT JOIN stocklist sl ON s.stockcode = sl.code
                    WHERE s.zscode = ?
                    ORDER BY s.stockcode
                """, [concept_code]).df()
                
                if len(df_stocks) == 0:
                    return pd.DataFrame()
                
                # 获取最新和前一个交易日的K线数据来计算涨跌幅
                df_kline = conn.execute("""
                    SELECT 
                        code,
                        trade_date,
                        close,
                        volume,
                        amount,
                        ROW_NUMBER() OVER (PARTITION BY code ORDER BY trade_date DESC) as rn
                    FROM kline_daily
                    WHERE code IN (
                        SELECT CASE 
                            WHEN stockcode LIKE '6%' THEN 'sh' || stockcode
                            WHEN stockcode LIKE '0%' OR stockcode LIKE '3%' THEN 'sz' || stockcode
                            WHEN stockcode LIKE '9%' THEN 'bj' || stockcode
                            ELSE NULL
                        END
                        FROM tdxzs_stock
                        WHERE zscode = ?
                    )
                    ORDER BY code, trade_date DESC
                """, [concept_code]).df()
                
                if len(df_kline) == 0:
                    return df_stocks
                
                # 处理K线数据，计算涨跌幅
                results = []
                for _, stock in df_stocks.iterrows():
                    stock_code = stock['股票代码']
                    stock_name = stock['股票名称']
                    
                    # 构造带市场前缀的代码
                    if stock_code.startswith('6'):
                        full_code = 'sh' + stock_code
                    elif stock_code.startswith('0') or stock_code.startswith('3'):
                        full_code = 'sz' + stock_code
                    elif stock_code.startswith('9'):
                        full_code = 'bj' + stock_code
                    else:
                        continue
                    
                    # 获取该股票的最新两天数据
                    stock_kline = df_kline[df_kline['code'] == full_code]
                    
                    if len(stock_kline) >= 1:
                        latest = stock_kline.iloc[0]
                        prev_close = None
                        
                        if len(stock_kline) >= 2:
                            prev = stock_kline.iloc[1]
                            prev_close = prev['close']
                        
                        close = latest['close']
                        change_pct = None
                        if prev_close and prev_close != 0:
                            change_pct = ((close - prev_close) / prev_close) * 100
                        
                        results.append({
                            '股票代码': stock_code,
                            '股票名称': stock_name,
                            '价格': close,
                            '涨幅': change_pct,
                            '成交量': latest['volume'],
                            '成交额': latest['amount']
                        })
                
                df_result = pd.DataFrame(results)
                return df_result
            except Exception as e:
                print(f"获取成分股详细数据失败: {e}")
                import traceback
                traceback.print_exc()
                return pd.DataFrame()
    
    def get_latest_trade_date(self):
        """获取最新交易日"""
        with duckdb.connect(self.db_path) as conn:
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
    
    def calculate_concept_metrics(self, concept_data):
        """计算概念指数指标"""
        if len(concept_data) < 2:
            return None
        
        df = concept_data.sort_values('trade_date')
        
        metrics = {}
        
        latest = df.iloc[-1]
        prev = df.iloc[-2]
        
        metrics['change'] = ((latest['close'] - prev['close']) / prev['close'] * 100) if prev['close'] != 0 else 0
        
        if len(df) >= 5:
            avg_vol_5 = df['volume'].tail(5).mean()
            metrics['volume_ratio'] = latest['volume'] / avg_vol_5 if avg_vol_5 > 0 else 1
        else:
            metrics['volume_ratio'] = 1
        
        metrics['amount'] = latest['amount']
        metrics['close'] = latest['close']
        
        return metrics
    
    def get_concept_stock_count(self, concept_code):
        """获取概念指数的成分股数量"""
        with duckdb.connect(self.db_path) as conn:
            try:
                df = conn.execute("""
                    SELECT COUNT(*) as count 
                    FROM tdxzs_stock
                    WHERE zscode = ?
                """, [concept_code]).df()
                if len(df) > 0:
                    return df.iloc[0]['count']
                return 0
            except Exception as e:
                print(f"获取成分股数量失败: {e}")
                return 0
    
    def filter_concepts(self, df_concepts, criteria):
        """根据筛选条件过滤概念指数"""
        if not criteria or len(df_concepts) == 0:
            return df_concepts
        
        filtered = df_concepts.copy()
        
        results = []
        
        for _, row in filtered.iterrows():
            market = row['market']
            code = row['zscode']
            
            data = self.get_concept_index_data(market, code)
            if len(data) == 0:
                continue
            
            metrics = self.calculate_concept_metrics(data)
            if not metrics:
                continue
            
            match = True
            
            if 'min_change' in criteria and metrics['change'] < criteria['min_change']:
                match = False
            if 'max_change' in criteria and metrics['change'] > criteria['max_change']:
                match = False
            if 'min_volume_ratio' in criteria and metrics['volume_ratio'] < criteria['min_volume_ratio']:
                match = False
            if 'min_amount' in criteria and metrics['amount'] < criteria['min_amount']:
                match = False
            
            if match:
                result = row.to_dict()
                result.update(metrics)
                # 添加股票数量
                result['stock_count'] = self.get_concept_stock_count(code)
                # 添加平均成交额
                if result['stock_count'] > 0:
                    result['avg_amount'] = metrics['amount'] / result['stock_count']
                else:
                    result['avg_amount'] = 0
                results.append(result)
        
        return pd.DataFrame(results)
