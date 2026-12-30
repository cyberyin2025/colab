import sys
import os
import pandas as pd
from typing import Optional, List, Dict

try:
    from pypinyin import lazy_pinyin
    PINYIN_AVAILABLE = True
except ImportError:
    PINYIN_AVAILABLE = False

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(current_dir)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from shared.tdxdata.db_config import get_db_path
import duckdb

def get_pinyin_abbr(text: str) -> str:
    """获取中文的拼音首字母：中国平安 → zgpa"""
    if not PINYIN_AVAILABLE:
        return text.lower()
    py_list = lazy_pinyin(text)
    return ''.join([p[0] for p in py_list]).lower()

def load_stock_list() -> List[Dict]:
    """加载股票代码表 + 自动生成拼音缩写"""
    try:
        db_path = get_db_path()
        conn = duckdb.connect(db_path)
        query = "SELECT code, name FROM stocklist ORDER BY code"
        df = conn.execute(query).fetchdf()
        conn.close()
        
        df['code'] = df['code'].str.strip().str.lower()
        df['code6'] = df['code'].str.extract(r'(\d{6})')
        df['pinyin_abbr'] = df['name'].apply(get_pinyin_abbr)
        
        return df.to_dict('records')
    except Exception as e:
        print(f"加载股票列表失败: {e}")
        return []

def search_stocks(input_text: str, stock_list: List[Dict]) -> List[Dict]:
    """智能搜索股票（支持代码、中文、拼音）"""
    input_text = input_text.strip().lower()
    if not input_text:
        return []
    
    matches = []
    for stock in stock_list:
        code6 = stock.get('code6', '')
        name = stock.get('name', '')
        abbr = stock.get('pinyin_abbr', '')
        
        if (input_text in code6 or
            input_text in name.lower() or
            input_text in abbr):
            matches.append(stock)
            if len(matches) >= 20:
                break
    
    return matches

def complete_stock_code(code: str) -> str:
    """自动补全股票代码前缀"""
    code = code.strip().lower()
    
    if len(code) == 6 and code.isdigit():
        if code.startswith('6'):
            return f'sh{code}'
        elif code.startswith('0') or code.startswith('3'):
            return f'sz{code}'
        elif code.startswith('8'):
            return f'bj{code}'
    
    return code

def load_from_table(code: str, table_name: str, units: int = 500) -> Optional[pd.DataFrame]:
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
        print(f"从 {table_name} 加载数据失败: {e}")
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

def load_kline_data(code: str, period: str, units: int = 500) -> Optional[pd.DataFrame]:
    """
    加载K线数据
    
    period: "分时图", "1分钟", "5分钟", "15分钟", "30分钟", "60分钟", "日线"
    """
    period_table_map = {
        "分时图": "kline_1min",
        "1分钟": "kline_1min",
        "5分钟": "kline_5min",
        "15分钟": "kline_5min",
        "30分钟": "kline_5min",
        "60分钟": "kline_5min",
        "日线": "kline_daily"
    }
    
    period_agg_map = {
        "分时图": 1,
        "1分钟": 1,
        "5分钟": 1,
        "15分钟": 3,
        "30分钟": 6,
        "60分钟": 12,
        "日线": 0
    }
    
    code = complete_stock_code(code)
    table_name = period_table_map.get(period, "kline_daily")
    agg_count = period_agg_map.get(period, 0)
    
    df = load_from_table(code, table_name, units)
    
    if df is None:
        return None
    
    if agg_count > 1:
        df = aggregate_kline(df, agg_count)
        df = df.tail(units).reset_index(drop=True)
    elif agg_count == 1 and len(df) > units:
        df = df.tail(units).reset_index(drop=True)
    
    return df
