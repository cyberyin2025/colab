import sys
import os
import pandas as pd
import numpy as np
from typing import Optional, Dict, List
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(current_dir)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from shared.tdxdata.db_config import get_db_path
import duckdb

try:
    import finplot as fplt
    FINPLOT_AVAILABLE = True
    
    fplt.background                 = '#080808'
    fplt.odd_plot_background        = '#080808'
    fplt.color                      = '#d0d0d0'
    fplt.cross_color                = '#666666'
    fplt.grid_color                 = '#222222'
    fplt.bull_color                 = '#ff4444'
    fplt.bear_color                 = '#00cc00'
    fplt.bull_border_color          = '#ff4444'
    fplt.bear_border_color          = '#00cc00'
    fplt.volume_bull_color          = '#ff4444'
    fplt.volume_bear_color          = '#00cc00'
    fplt.sma_colors                 = ['#ffff00','#00a0ff','#ff00ff','#ffffff']
    fplt.cross_hair_font_color      = '#ffffff'
    fplt.background_plot            = '#080808'
    fplt.axis_color                 = '#444444'
    
except ImportError:
    FINPLOT_AVAILABLE = False
    print("警告: finplot 未安装，请运行: pip install finplot")
    print("尝试继续导入...")


class FinplotKlineViewer:
    """使用 finplot 的 K 线图查看器，支持动态缩放和周期切换"""
    
    def __init__(self):
        self.code = "sz300842"
        self.period = 5
        self.df = None
        self.period_options = {
            0: "1分钟",
            1: "5分钟",
            2: "15分钟",
            3: "30分钟",
            4: "60分钟",
            5: "日线",
            6: "周线",
            7: "月线"
        }
        self.period_table_map = {
            0: "kline_1min",
            1: "kline_5min",
            2: "kline_5min",
            3: "kline_5min",
            4: "kline_5min",
            5: "kline_daily",
            6: "kline_daily",
            7: "kline_daily"
        }
        self.period_agg_map = {
            0: 1,
            1: 1,
            2: 3,
            3: 6,
            4: 12,
            5: 0,
            6: 0,
            7: 0
        }
    
    def complete_stock_code(self, code: str) -> str:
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
    
    def load_from_table(self, code: str, table_name: str, units: int = 500) -> Optional[pd.DataFrame]:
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
    
    def aggregate_kline(self, df: pd.DataFrame, agg_count: int) -> pd.DataFrame:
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
    
    def load_data(self, code: str, period: int, units: int = 500) -> Optional[pd.DataFrame]:
        """加载数据"""
        code = self.complete_stock_code(code)
        self.code = code
        self.period = period
        
        table_name = self.period_table_map[period]
        agg_count = self.period_agg_map[period]
        
        df = self.load_from_table(code, table_name, units)
        
        if df is None:
            return None
        
        if agg_count > 1:
            df = self.aggregate_kline(df, agg_count)
            df = df.tail(units).reset_index(drop=True)
        elif agg_count == 1 and len(df) > units:
            df = df.tail(units).reset_index(drop=True)
        
        df['datetime'] = df['minute_time']
        
        df = df.rename(columns={
            'open': 'Open',
            'high': 'High',
            'low': 'Low',
            'close': 'Close',
            'volume': 'Volume'
        })
        
        df = df.set_index('datetime')
        
        return df
    
    def plot_kline(self, df: pd.DataFrame, code: str, period_name: str):
        """使用 finplot 绘制 K 线图"""
        ax = fplt.create_plot(f"{code} {period_name} K线图", init_zoom_periods=100, maximize=False, rows=2)
        
        fplt.candlestick_ochl(df[['Open', 'Close', 'High', 'Low']], ax=ax[0])
        
        fplt.volume_ocv(df[['Open', 'Close', 'Volume']], ax=ax[1])
        
        fplt.add_crosshair_info(self._crosshair_info)
        
        fplt.show()
    
    def _crosshair_info(self, x, y, ax):
        """十字光标信息"""
        if self.df is None or x not in self.df.index:
            return ""
        
        row = self.df.loc[x]
        return f"{x.strftime('%Y-%m-%d %H:%M' if '分钟' in self.period_options[self.period] else '%Y-%m-%d')} O:{row['Open']:.2f} H:{row['High']:.2f} L:{row['Low']:.2f} C:{row['Close']:.2f} V:{int(row['Volume'])}"


def main():
    if not FINPLOT_AVAILABLE:
        print("\n错误: finplot 未安装！")
        print("请运行以下命令安装: pip install finplot")
        print("\n或者尝试使用: pip install --user finplot")
        sys.exit(1)
    
    print("=" * 80)
    print("Finplot K线图查看器")
    print("=" * 80)
    
    viewer = FinplotKlineViewer()
    
    print("\n第一步：选择股票")
    print("-" * 50)
    print("请输入股票代码（默认: sz300842）: ", end="")
    code_input = input().strip()
    if not code_input:
        code = "sz300842"
    else:
        code = viewer.complete_stock_code(code_input)
    
    print("\n第二步：选择周期")
    print("-" * 50)
    print("请选择分析周期（默认: 5-日线）:")
    print("-" * 50)
    for p in sorted(viewer.period_options.keys()):
        default_mark = " [回车默认]" if p == 5 else ""
        print(f"  {p}. {viewer.period_options[p]}{default_mark}")
    print("-" * 50)
    print(f"请输入选项编号（0-{max(viewer.period_options.keys())}）: ", end="")
    period_input = input().strip()
    if not period_input:
        period = 5
    else:
        try:
            period = int(period_input)
            if period not in viewer.period_options:
                print(f"输入无效，使用默认值 5（日线）")
                period = 5
        except ValueError:
            print("输入无效，使用默认值 5（日线）")
            period = 5
    
    print("\n第三步：选择数据长度")
    print("-" * 50)
    print(f"请输入加载单位数（默认: 500）: ", end="")
    units_input = input().strip()
    if not units_input:
        units = 500
    else:
        try:
            units = int(units_input)
        except ValueError:
            print("输入无效，使用默认值 500")
            units = 500
    
    print(f"\n正在从数据库加载 {code} 的{viewer.period_options[period]}数据...")
    df = viewer.load_data(code, period, units)
    
    if df is None or len(df) == 0:
        print("\n❌ 未找到数据！")
        return
    
    print(f"成功加载 {len(df)} 条数据")
    viewer.df = df
    
    print("\n正在打开 K 线图...")
    print("提示：使用鼠标滚轮缩放，拖拽平移，右键菜单切换周期")
    viewer.plot_kline(df, code, viewer.period_options[period])
    
    print("\n分析完成！")


if __name__ == "__main__":
    main()
