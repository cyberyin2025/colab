"""
K线图绘制测试程序
测试股票、概念指数、行业指数的K线图绘制

使用方法：
    python test_kline_plotter.py --code sh600000 --name 浦发银行 --days 60
    python test_kline_plotter.py --code sh000001 --name 上证指数 --days 60 --data_source akshare
    python test_kline_plotter.py --code sh600000 --name 浦发银行 --period 60m
"""

import sys
import os
import argparse

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from legacy.plotdraw.kline_plotter import KLinePlotter, plot_kline


def main():
    """
    主函数：解析命令行参数并绘制K线图
    """
    parser = argparse.ArgumentParser(description='K线图绘制测试程序')
    
    parser.add_argument('--code', type=str, required=True, 
                        help='股票或指数代码，例如：sh600000, sz000001, sh000001')
    parser.add_argument('--name', type=str, default='', 
                        help='股票或指数名称，例如：浦发银行，上证指数')
    parser.add_argument('--days', type=int, default=60, 
                        help='显示最近多少天的数据，默认60天')
    parser.add_argument('--period', type=str, default='day', 
                        choices=['day', '1m', '5m', '15m', '30m', '60m'],
                        help='周期类型，默认日线（day）')
    parser.add_argument('--data_source', type=str, default='local_tdx', 
                        choices=['local_tdx', 'remote_tdx', 'akshare', 'baostock'],
                        help='数据源，默认使用本地通达信（local_tdx）')
    parser.add_argument('--save_path', type=str, default=None,
                        help='保存图片的路径，例如：output/sh600000_day.png')
    parser.add_argument('--no_show', action='store_true',
                        help='不显示图表，只保存')
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("K线图绘制测试")
    print("=" * 80)
    print(f"代码: {args.code}")
    print(f"名称: {args.name or '未指定'}")
    print(f"天数: {args.days}")
    print(f"周期: {args.period}")
    print(f"数据源: {args.data_source}")
    if args.save_path:
        print(f"保存路径: {args.save_path}")
    print("=" * 80)
    print()
    
    # 绘制K线图
    try:
        plotter = KLinePlotter(default_data_source=args.data_source)
        plotter.plot_kline(
            code=args.code,
            name=args.name,
            days=args.days,
            data_source=args.data_source,
            period=args.period,
            save_path=args.save_path,
            show=not args.no_show
        )
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


def test_examples():
    """
    测试多个示例
    """
    print("=" * 80)
    print("运行多个示例测试")
    print("=" * 80)
    
    # 测试示例 - 默认使用local_tdx
    examples = [
        ("sh600000", "浦发银行", 60, "local_tdx", "day"),
        ("sz000001", "平安银行", 60, "local_tdx", "day"),
        ("sh000001", "上证指数", 60, "local_tdx", "day"),
        ("sz399001", "深证成指", 60, "local_tdx", "day"),
    ]
    
    plotter = KLinePlotter(default_data_source="local_tdx")
    
    for code, name, days, data_source, period in examples:
        print(f"\n{'=' * 80}")
        print(f"测试: {name} ({code}) - {period}")
        print(f"{'=' * 80}")
        
        try:
            plotter.plot_kline(
                code=code,
                name=name,
                days=days,
                data_source=data_source,
                period=period,
                save_path=None,
                show=False
            )
        except Exception as e:
            print(f"❌ 测试失败: {e}")
    
    print(f"\n{'=' * 80}")
    print("示例测试完成！图片已保存到output目录")
    print("=" * 80)


if __name__ == "__main__":
    # 如果有命令行参数，使用命令行模式
    if len(sys.argv) > 1:
        sys.exit(main())
    else:
        # 否则运行示例测试
        print("未提供命令行参数，运行示例测试...")
        print()
        test_examples()
