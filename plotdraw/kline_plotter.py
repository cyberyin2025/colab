"""
K线图绘制程序
绘制蜡烛图和成交量

主要功能：
1. 绘制股票/指数的K线图（蜡烛图）
2. 同时显示成交量
3. 支持自定义时间范围
4. 支持多种样式
5. 默认使用本地通达信数据源
6. 图片保存到output目录
"""

import sys
import os
import pandas as pd
import matplotlib.pyplot as plt
from typing import Optional
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from shared.datasource.public_data_interface import PublicDataInterface, get_public_data_interface


class KLinePlotter:
    """
    K线图绘制类
    用于绘制股票和指数的K线图及成交量
    """
    
    def __init__(self, default_data_source: str = "local_tdx"):
        """
        初始化K线图绘制器
        
        Parameters:
            default_data_source (str): 默认数据源，盘后分析默认使用本地通达信
        """
        self.pdi = get_public_data_interface(default_data_source=default_data_source)
        
        # 设置中文字体
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False
        
        # 确保output目录存在
        self.output_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            'output'
        )
        os.makedirs(self.output_dir, exist_ok=True)
    
    def plot_kline(
        self,
        code: str,
        name: str = "",
        days: int = 60,
        data_source: Optional[str] = None,
        period: str = "day",
        save_path: Optional[str] = None,
        show: bool = True
    ):
        """
        绘制K线图（蜡烛图 + 成交量）
        
        Parameters:
            code (str): 股票或指数代码
            name (str): 股票或指数名称，用于标题显示
            days (int): 显示最近多少天的数据，默认60天
            data_source (Optional[str]): 指定数据源，为None则使用默认数据源（local_tdx）
            period (str): 周期类型，可选值：day（日线）、1m、5m、15m、30m、60m（分钟线）
            save_path (Optional[str]: 保存图片的路径，为None则自动生成
            show (bool): 是否显示图表，默认为True
        """
        # 如果没有指定数据源，使用默认的local_tdx
        if data_source is None:
            data_source = "local_tdx"
        
        display_name = f"{name} {code}" if name else code
        print(f"正在从 {data_source} 获取 {display_name} 的数据...")
        
        try:
            # 获取数据
            df = self.pdi.get_daily_data(code, days=days, data_source=data_source)
            
            if len(df) == 0:
                print("❌ 没有获取到数据")
                return
            
            print(f"✅ 获取到 {len(df)} 条数据")
            
            # 准备数据
            df_plot = df.copy()
            
            # 设置日期索引
            if 'date' in df_plot.columns:
                df_plot.set_index('date', inplace=True)
            
            # 确保列名正确（mplfinance需要特定的列名）
            column_mapping = {
                'open': 'Open',
                'high': 'High',
                'low': 'Low',
                'close': 'Close',
                'volume': 'Volume'
            }
            
            for old_col, new_col in column_mapping.items():
                if old_col in df_plot.columns and new_col not in df_plot.columns:
                    df_plot[new_col] = df_plot[old_col]
            
            # 确保所有必要的列都存在
            required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
            for col in required_cols:
                if col not in df_plot.columns:
                    print(f"❌ 缺少必要的列: {col}")
                    return
            
            # 生成保存路径
            if save_path is None:
                # 生成文件名：代码_周期.后缀
                period_suffix = self._get_period_suffix(period)
                save_path = os.path.join(self.output_dir, f"{code}_{period_suffix}.png")
            
            # 创建图表
            self._plot_mplfinance(df_plot, display_name, save_path, show, period)
            
        except Exception as e:
            print(f"❌ 绘制K线图失败: {e}")
            import traceback
            traceback.print_exc()
    
    def _get_period_suffix(self, period: str) -> str:
        """
        获取周期后缀
        
        Parameters:
            period (str): 周期类型
        
        Returns:
            str: 周期后缀
        """
        period_map = {
            "day": "day",
            "1m": "1m",
            "5m": "5m",
            "15m": "15m",
            "30m": "30m",
            "60m": "60m"
        }
        return period_map.get(period.lower(), "day")
    
    def _plot_mplfinance(
        self,
        df: pd.DataFrame,
        title: str,
        save_path: Optional[str] = None,
        show: bool = True,
        period: str = "day"
    ):
        """
        使用mplfinance绘制K线图
        
        Parameters:
            df (pandas.DataFrame): 包含OHLCV数据的DataFrame
            title (str): 图表标题（包含股票名称和代码）
            save_path (Optional[str]): 保存路径
            show (bool): 是否显示
            period (str): 周期类型
        """
        try:
            import mplfinance as mpf
            
            # 设置图表样式
            mc = mpf.make_marketcolors(
                up='red',
                down='green',
                edge='inherit',
                wick='inherit',
                volume='in',
                inherit=True
            )
            
            s = mpf.make_mpf_style(
                marketcolors=mc,
                gridstyle='-',
                y_on_right=False,
                rc={'font.sans-serif': ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']}
            )
            
            # 创建addplot用于成交量
            ap = [
                mpf.make_addplot(df['Volume'], type='bar', panel=1, color='dimgray', alpha=0.7)
            ]
            
            # 绘制K线图
            period_name = self._get_period_name(period)
            fig, axes = mpf.plot(
                df,
                type='candle',
                style=s,
                title=f'{title} {period_name}K线图',
                ylabel='价格',
                ylabel_lower='成交量',
                addplot=ap,
                volume=False,
                panel_ratios=(4, 1),
                figratio=(12, 8),
                figscale=1.2,
                returnfig=True,
                show_nontrading=False
            )
            
            # 保存图片
            if save_path:
                os.makedirs(os.path.dirname(save_path) if os.path.dirname(save_path) else '.', exist_ok=True)
                fig.savefig(save_path, dpi=150, bbox_inches='tight')
                print(f"✅ 图片已保存到: {save_path}")
            
            # 显示图表
            if show:
                plt.show()
            else:
                plt.close(fig)
                
        except ImportError:
            print("警告: mplfinance未安装，使用matplotlib基础绘制")
            self._plot_basic(df, title, save_path, show, period)
        except Exception as e:
            print(f"mplfinance绘制失败，使用基础绘制: {e}")
            self._plot_basic(df, title, save_path, show, period)
    
    def _get_period_name(self, period: str) -> str:
        """
        获取周期名称
        
        Parameters:
            period (str): 周期类型
        
        Returns:
            str: 周期名称
        """
        period_name_map = {
            "day": "日",
            "1m": "1分钟",
            "5m": "5分钟",
            "15m": "15分钟",
            "30m": "30分钟",
            "60m": "60分钟"
        }
        return period_name_map.get(period.lower(), "日")
    
    def _plot_basic(
        self,
        df: pd.DataFrame,
        title: str,
        save_path: Optional[str] = None,
        show: bool = True,
        period: str = "day"
    ):
        """
        使用基础matplotlib绘制K线图（备用方案）
        
        Parameters:
            df (pandas.DataFrame): 包含OHLCV数据的DataFrame
            title (str): 图表标题（包含股票名称和代码）
            save_path (Optional[str]): 保存路径
            show (bool): 是否显示
            period (str): 周期类型
        """
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), gridspec_kw={'height_ratios': [4, 1]})
        
        # 设置中文字体
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False
        
        # 绘制K线图
        dates = range(len(df))
        
        for i in dates:
            row = df.iloc[i]
            open_price = row['Open']
            close_price = row['Close']
            high_price = row['High']
            low_price = row['Low']
            
            # 绘制影线
            ax1.plot([i, i], [low_price, high_price], color='black', linewidth=1)
            
            # 绘制实体
            if close_price >= open_price:
                color = 'red'
                rect_bottom = open_price
                rect_height = close_price - open_price
            else:
                color = 'green'
                rect_bottom = close_price
                rect_height = open_price - close_price
            
            ax1.bar(i, rect_height, bottom=rect_bottom, color=color, width=0.6)
        
        # 设置K线图
        period_name = self._get_period_name(period)
        ax1.set_title(f'{title} {period_name}K线图', fontsize=16)
        ax1.set_ylabel('价格', fontsize=12)
        ax1.grid(True, alpha=0.3)
        
        # 设置X轴标签
        tick_positions = dates[::max(1, len(dates) // 10)]
        tick_labels = [df.index[i].strftime('%Y-%m-%d') if hasattr(df.index[i], 'strftime') else str(df.index[i]) for i in tick_positions]
        ax1.set_xticks(tick_positions)
        ax1.set_xticklabels(tick_labels, rotation=45)
        
        # 绘制成交量
        ax2.bar(dates, df['Volume'], color='gray', alpha=0.7, width=0.6)
        ax2.set_ylabel('成交量', fontsize=12)
        ax2.set_xticks(tick_positions)
        ax2.set_xticklabels(tick_labels, rotation=45)
        ax2.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        # 保存图片
        if save_path:
            os.makedirs(os.path.dirname(save_path) if os.path.dirname(save_path) else '.', exist_ok=True)
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            print(f"✅ 图片已保存到: {save_path}")
        
        # 显示图表
        if show:
            plt.show()
        else:
            plt.close()


def plot_kline(
    code: str,
    name: str = "",
    days: int = 60,
    data_source: Optional[str] = "local_tdx",
    period: str = "day",
    save_path: Optional[str] = None,
    show: bool = True
):
    """
    便捷函数：绘制K线图
    
    Parameters:
        code (str): 股票或指数代码
        name (str): 股票或指数名称
        days (int): 显示最近多少天的数据
        data_source (Optional[str]): 数据源，默认使用local_tdx
        period (str): 周期类型，可选值：day、1m、5m、15m、30m、60m
        save_path (Optional[str]): 保存路径
        show (bool): 是否显示
    
    Returns:
        KLinePlotter: K线图绘制器实例
    """
    plotter = KLinePlotter(default_data_source=data_source or "local_tdx")
    plotter.plot_kline(code, name, days, data_source, period, save_path, show)
    return plotter
