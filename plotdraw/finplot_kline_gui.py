import sys
import os
import pandas as pd
import tkinter as tk
from tkinter import ttk, messagebox, Listbox, Scrollbar, StringVar
from typing import Optional, List, Dict

KEYBOARD_AVAILABLE = False
try:
    import keyboard
    KEYBOARD_AVAILABLE = True
except ImportError:
    pass

from pypinyin import lazy_pinyin

def get_pinyin_abbr(text):
    """获取中文的拼音首字母：中国平安 → zgpa"""
    py_list = lazy_pinyin(text)
    return ''.join([p[0] for p in py_list]).lower()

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
    
    plot_windows = {}
    master_axis = None
    
except ImportError:
    FINPLOT_AVAILABLE = False
    print("警告: finplot 未安装，请运行: pip install finplot")


class FinplotKlineViewerGUI:
    """带 GUI 的 finplot K 线图查看器"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Finplot K线图查看器（通达信风格）")
        self.root.geometry("800x600")
        
        self.df_dict = {}
        self.current_code = "300842"
        self.stock_list = self.load_stock_list()
        
        self.period_options = {
            0: "1分钟",
            1: "5分钟",
            2: "15分钟",
            3: "30分钟",
            4: "60分钟",
            5: "日线"
        }
        self.period_table_map = {
            0: "kline_1min",
            1: "kline_5min",
            2: "kline_5min",
            3: "kline_5min",
            4: "kline_5min",
            5: "kline_daily"
        }
        self.period_agg_map = {
            0: 1,
            1: 1,
            2: 3,
            3: 6,
            4: 12,
            5: 0
        }
        
        self.code_var = StringVar()
        self.code_var.trace('w', self.on_code_input)
        self.suggestion_listbox = None
        self.suggestion_frame = None
        
        self._create_widgets()
        self.register_keyboard_events()
    
    def load_stock_list(self) -> List[Dict]:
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
            messagebox.showerror("错误", f"加载股票列表失败: {e}")
            return []
    
    def on_code_input(self, *args):
        """股票代码输入时的智能提示（支持代码、中文、拼音）"""
        input_text = self.code_var.get().strip().lower()
        if not input_text:
            if self.suggestion_listbox:
                self.suggestion_listbox.destroy()
                self.suggestion_frame = None
            return
        
        matches = []
        for stock in self.stock_list:
            code6 = stock.get('code6', '')
            name = stock.get('name', '')
            abbr = stock.get('pinyin_abbr', '')
            
            if (input_text in code6 or
                input_text in name.lower() or
                input_text in abbr):
                matches.append(f"{code6} - {name} [{abbr}]")
                if len(matches) >= 20:
                    break
        
        if self.suggestion_frame:
            self.suggestion_frame.destroy()
        self.suggestion_frame = ttk.Frame(self.code_entry.master)
        self.suggestion_frame.place(x=self.code_entry.winfo_x(), 
                                    y=self.code_entry.winfo_y() + self.code_entry.winfo_height(),
                                    width=self.code_entry.winfo_width())
        
        self.suggestion_listbox = Listbox(self.suggestion_frame, font=('Arial', 10), height=min(len(matches), 10))
        scrollbar = Scrollbar(self.suggestion_frame, orient=tk.VERTICAL, command=self.suggestion_listbox.yview)
        self.suggestion_listbox.config(yscrollcommand=scrollbar.set)
        
        for match in matches:
            self.suggestion_listbox.insert(tk.END, match)
        
        self.suggestion_listbox.bind('<Button-1>', self.on_suggestion_click)
        self.suggestion_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    def on_suggestion_click(self, event):
        """选择智能提示项"""
        selection = self.suggestion_listbox.get(self.suggestion_listbox.curselection())
        if selection:
            code = selection.split(" - ")[0]
            self.code_var.set(code)
            self.suggestion_frame.destroy()
            self.suggestion_frame = None
    
    def register_keyboard_events(self):
        """注册键盘事件（上下箭头缩放）"""
        if not KEYBOARD_AVAILABLE:
            return
        try:
            keyboard.add_hotkey('up', self.zoom_in)
            keyboard.add_hotkey('down', self.zoom_out)
        except Exception:
            pass
    
    def zoom_in(self):
        """放大K线（上箭头）"""
        global plot_windows, master_axis
        if master_axis is not None:
            try:
                current_range = master_axis.viewRange()[0]
                center = (current_range[0] + current_range[1]) / 2
                width = current_range[1] - current_range[0]
                new_width = width * 0.8
                new_range = [center - new_width/2, center + new_width/2]
                master_axis.vb.setXRange(*new_range, padding=0)
            except Exception:
                pass
    
    def zoom_out(self):
        """缩小K线（下箭头）"""
        global plot_windows, master_axis
        if master_axis is not None:
            try:
                current_range = master_axis.viewRange()[0]
                center = (current_range[0] + current_range[1]) / 2
                width = current_range[1] - current_range[0]
                new_width = width * 1.25
                new_range = [center - new_width/2, center + new_width/2]
                master_axis.vb.setXRange(*new_range, padding=0)
            except Exception:
                pass
    
    def sync_view_range(self, ax_changed):
        """同步所有图表的视图范围"""
        global plot_windows, master_axis
        try:
            view_range = ax_changed.viewRange()
            for period_code, (ax, df) in plot_windows.items():
                if ax[0] != ax_changed:
                    ax[0].vb.setXRange(*view_range[0], padding=0)
                    ax[1].vb.setXRange(*view_range[0], padding=0)
        except Exception:
            pass
    
    def _create_widgets(self):
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        ttk.Label(main_frame, text="显示周期:", font=('Arial', 12)).grid(row=0, column=0, sticky=tk.W, pady=10)
        period_frame = ttk.Frame(main_frame)
        period_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=10)
        
        self.period_vars = {}
        col_idx = 0
        for period_code, period_name in sorted(self.period_options.items()):
            var = tk.BooleanVar(value=(period_code == 5))
            self.period_vars[period_code] = var
            chk = ttk.Checkbutton(period_frame, text=period_name, variable=var)
            chk.grid(row=0, column=col_idx, padx=5)
            col_idx += 1
        
        ttk.Label(main_frame, text="股票代码:", font=('Arial', 12)).grid(row=1, column=0, sticky=tk.W, pady=10)
        self.code_entry = ttk.Entry(main_frame, textvariable=self.code_var, font=('Arial', 12), width=20)
        self.code_entry.insert(0, "300842")
        self.code_entry.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=10)
        
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=20)
        
        self.plot_button = ttk.Button(btn_frame, text="打开 K 线图", command=self.plot_kline, width=15)
        self.plot_button.grid(row=0, column=0, padx=10)
        
        self.close_all_btn = ttk.Button(btn_frame, text="关闭所有图表", command=self.close_all_plots, width=15)
        self.close_all_btn.grid(row=0, column=1, padx=10)
        
        info_frame = ttk.LabelFrame(main_frame, text="使用说明", padding="10")
        info_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)
        
        info_text = (
            "• 鼠标滚轮：缩放\n"
            "• 鼠标拖拽：平移\n"
            "• 上下箭头键：缩放\n"
            "• 左右箭头键：平移\n"
            "• 右键菜单：更多功能\n"
            "• 多窗口联动：一个窗口缩放/平移，其他窗口同步\n"
            "• 支持从 kline_daily（日线）和 kline_5min（分钟线）表读取数据"
        )
        ttk.Label(info_frame, text=info_text, justify=tk.LEFT).grid(row=0, column=0, sticky=tk.W)
    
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
            messagebox.showerror("错误", f"从 {table_name} 加载数据失败: {e}")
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
        self.current_code = code
        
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
    
    def close_all_plots(self):
        """关闭所有K线图表"""
        global plot_windows
        plot_windows.clear()
        try:
            fplt.close()
        except Exception:
            pass
    
    def plot_kline(self):
        """绘制多周期K线图"""
        code = self.code_var.get().strip()
        if not code or len(code) != 6 or not code.isdigit():
            messagebox.showerror("错误", "请输入6位数字的股票代码")
            return
        
        selected_periods = [p for p, var in self.period_vars.items() if var.get()]
        if not selected_periods:
            messagebox.showerror("错误", "请至少选择一个时间周期")
            return
        
        units = 1000
        
        self.plot_button.config(state=tk.DISABLED, text="正在加载...")
        self.root.update()
        
        self.df_dict.clear()
        load_success = False
        for period in selected_periods:
            df = self.load_data(code, period, units)
            if df is not None and len(df) > 0:
                self.df_dict[period] = df
                load_success = True
        
        if not load_success:
            self.plot_button.config(state=tk.NORMAL, text="打开 K 线图")
            messagebox.showerror("错误", "未找到任何周期的数据")
            return
        
        self.plot_button.config(state=tk.NORMAL, text="打开 K 线图")
        
        self._show_multi_period_plots(code, selected_periods)
    
    def _show_multi_period_plots(self, code: str, periods: List[int]):
        """显示多周期K线图"""
        global plot_windows, master_axis
        plot_windows.clear()
        master_axis = None
        
        for period in periods:
            period_name = self.period_options[period]
            df = self.df_dict[period]
            
            ax = fplt.create_plot(f"{code} {period_name} K线图", 
                                 init_zoom_periods=100, 
                                 maximize=False, 
                                 rows=2)
            
            fplt.candlestick_ochl(df[['Open', 'Close', 'High', 'Low']], ax=ax[0])
            fplt.volume_ocv(df[['Open', 'Close', 'Volume']], ax=ax[1])
            
            fplt.add_crosshair_info(lambda x, y, ax, p=period, d=df: 
                                  self._crosshair_info(x, y, ax, d, self.period_options[p]))
            
            plot_windows[period] = (ax, df)
            
            if master_axis is None:
                master_axis = ax[0]
            else:
                ax[0].setXLink(master_axis)
                ax[1].setXLink(master_axis)
        
        fplt.show()
    
    def _crosshair_info(self, x, y, ax, df, period_name):
        """十字光标信息"""
        if x not in df.index:
            return ""
        
        row = df.loc[x]
        return f"{x.strftime('%Y-%m-%d %H:%M' if '分钟' in period_name else '%Y-%m-%d')} O:{row['Open']:.2f} H:{row['High']:.2f} L:{row['Low']:.2f} C:{row['Close']:.2f} V:{int(row['Volume'])}"


def main():
    if not FINPLOT_AVAILABLE:
        print("\n错误: finplot 未安装！")
        print("请运行以下命令安装: pip install finplot")
        print("\n或者尝试使用: pip install --user finplot")
        sys.exit(1)
    
    root = tk.Tk()
    app = FinplotKlineViewerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
