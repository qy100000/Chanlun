import argparse
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from chanlun import analyze

def main():
    parser = argparse.ArgumentParser(
        description="缠论分析工具 - 基于通达信本地数据",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py                    # 上证指数日线分析
  python main.py -c 600001          # 浦发银行日线分析
  python main.py -c 000001 -p day   # 平安银行日线分析
  python main.py -c 600001 -p 5min -d 300  # 5分钟线分析最近300条
        """
    )
    parser.add_argument("-c", "--code", default="999999",
                        help="股票代码，默认999999（上证指数）")
    parser.add_argument("-p", "--period", default="day",
                        choices=["day", "5min", "30min"],
                        help="分析周期: day(日线), 5min(五分钟), 30min(三十分钟)，默认day")
    parser.add_argument("-d", "--days", type=int, default=500,
                        help="数据条数，默认500")
    parser.add_argument("-s", "--save", action="store_true",
                        help="仅保存图表不弹窗")

    args = parser.parse_args()

    code = args.code.strip()
    if len(code) != 6:
        print("错误: 股票代码必须是6位数字")
        sys.exit(1)

    analyze(code, period=args.period, days=args.days)

if __name__ == "__main__":
    main()
