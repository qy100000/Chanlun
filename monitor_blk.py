import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from datetime import datetime
import pandas as pd

from gui import analyze_stock
from visualizer import plot_chart

BASE_DIR = os.path.dirname(__file__)
TDX_PATH = r"C:\new_tdx"
CHART_DIR = os.path.join(BASE_DIR, "backtest_results", "signals_charts")
CSV_DIR = os.path.join(BASE_DIR, "backtest_results")

SIG_MAP = {
    "第一类买点": "B1", "第二类买点": "B2", "第三类买点": "B3",
    "第一类卖点": "S1", "第二类卖点": "S2", "第三类卖点": "S3",
}


def load_stocks(blk_path):
    if not os.path.exists(blk_path):
        print(f"[错误] 未找到板块文件: {blk_path}")
        return []
    with open(blk_path, "rb") as f:
        data = f.read().decode("gbk")
    stocks = []
    for line in data.strip().split("\r\n"):
        line = line.strip()
        if not line:
            continue
        flag, code = line[0], line[1:]
        if flag not in ("0", "1"):
            continue
        stocks.append(code)
    return stocks


def scan(blk_path=None):
    if blk_path is None:
        blk_path = os.path.join(TDX_PATH, "T0002", "blocknew", "MONITOR_LIST.blk")
    os.makedirs(CHART_DIR, exist_ok=True)
    scan_date = datetime.now().strftime("%Y%m%d")
    csv_path = os.path.join(CSV_DIR, f"signals_{scan_date}.csv")
    latest_date = ""

    stocks = load_stocks(blk_path)
    print(f"板块: {blk_path}")
    print(f"共 {len(stocks)} 只股票\n")

    csv_rows = []
    signals_found = 0
    no_data = 0
    t0 = time.time()

    for idx, code in enumerate(stocks, 1):
        try:
            r = analyze_stock(code)
        except FileNotFoundError:
            print(f"  [{idx}/{len(stocks)}] {code}  无数据")
            no_data += 1
            continue
        except ValueError as e:
            print(f"  [{idx}/{len(stocks)}] {code}  {e}")
            no_data += 1
            continue

        name = r["name"]
        signals = r["signals"]
        kdf = r["kdf"]
        strokes = r["strokes"]
        centrals = r["centrals"]
        divergence = r["divergence_type"]
        latest_date = kdf.iloc[-1]["date"]
        latest_close = kdf.iloc[-1]["close"]

        if not signals:
            print(f"  [{idx}/{len(stocks)}] {code} ({name})  无信号")
            continue

        sig_names = [s[0] for s in signals]
        sig_shorts = [SIG_MAP.get(s, s) for s in sig_names]
        sig_str = "、".join(sig_names)
        sig_short_str = "_".join(sig_shorts)

        print(f"  [{idx}/{len(stocks)}] {code} ({name})  {sig_str}")
        signals_found += 1

        csv_rows.append({
            "日期": latest_date,
            "股票代码": code,
            "股票名称": name,
            "信号类型": sig_short_str,
            "信号说明": sig_str,
            "收盘价": latest_close,
            "笔数": len(strokes),
            "中枢数": len(centrals),
        })

        fname = f"{latest_date}_{code}{name}_{sig_short_str}_signals.png"
        try:
            plot_chart(code, name, "day", kdf, r["merged"], strokes, centrals,
                       signals, divergence, output_dir=CHART_DIR, filename=fname)
        except Exception as e:
            print(f"    [{code}] 绘图失败: {e}")

    elapsed = time.time() - t0
    print(f"\n{'=' * 50}")
    print(f"扫描完成 ({elapsed:.0f}秒)")
    print(f"共检查: {len(stocks)} 只")
    print(f"有信号: {signals_found} 只")
    print(f"无数据: {no_data} 只")
    print(f"无信号: {len(stocks) - signals_found - no_data} 只")

    if csv_rows:
        df_csv = pd.DataFrame(csv_rows)
        df_csv.to_csv(csv_path, index=False, encoding="utf-8-sig")
        print(f"\n信号清单: {csv_path}")
        print(df_csv.to_string(index=False))
    else:
        print("\n无信号股票")

    print(f"\n图表目录: {CHART_DIR}/")


if __name__ == "__main__":
    blk_arg = sys.argv[1] if len(sys.argv) > 1 else None
    scan(blk_arg)
