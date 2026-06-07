import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from datetime import datetime
import pandas as pd
from tdx_reader import read_day_file, get_stock_name
from merge import merge_klines
from fractal import mark_typings
from stroke import generate_strokes
from trend_central import divide_trend_central, mark_trend_type
from divergence import find_latest_divergence
from trade_signal import check_signals
from visualizer import plot_chart

def calc_macd(df, short=12, long_=26, m=9):
    df = df.copy()
    df["ema_12"] = df["close"].ewm(span=short, adjust=False).mean()
    df["ema_26"] = df["close"].ewm(span=long_, adjust=False).mean()
    df["dif"] = df["ema_12"] - df["ema_26"]
    df["dea"] = df["dif"].ewm(span=m, adjust=False).mean()
    df["macd"] = 2 * (df["dif"] - df["dea"])
    return df

def analyze(code, days=500):
    df = read_day_file(code)
    if df is None or len(df) == 0:
        return None, None, None, None, None, None, None, None
    name = get_stock_name(code) or ""
    df = df.tail(min(days, len(df))).reset_index(drop=True)
    df = calc_macd(df)
    klines = []
    for idx, (_, row) in enumerate(df.iterrows()):
        klines.append(dict(
            index=idx, date=row["date"],
            open=row["open"], high=row["high"], low=row["low"], close=row["close"],
            volume=row.get("volume", 0), amount=row.get("amount", 0),
            starttime=row["date"], endtime=row["date"],
            start_idx=idx, end_idx=idx, count=1, direction=0,
            typing=0, is_merge=0,
            macd=row.get("macd", 0), dif=row.get("dif", 0), dea=row.get("dea", 0),
        ))
    merged = merge_klines(klines)
    if merged and len(merged) >= 3:
        mark_typings(merged)
    strokes = []
    if merged and len(merged) >= 3:
        strokes = generate_strokes(merged, klines)
    centrals = []
    if len(strokes) >= 3:
        centrals = divide_trend_central(strokes)
        if centrals:
            mark_trend_type(centrals)
    divergence = find_latest_divergence(strokes, klines)
    signals = check_signals(strokes, centrals, klines, klines)
    return signals, name, df, merged, strokes, centrals, divergence, klines

with open(r"C:\new_tdx\T0002\blocknew\MONITOR_LIST.blk", "rb") as f:
    data = f.read().decode("gbk")
raw_codes = [c.strip() for c in data.strip().split("\r\n") if c.strip()]

today_str = datetime.now().strftime("%Y%m%d")
results = []
no_signal = []
no_data = []

for raw in raw_codes:
    market_flag = raw[0]
    code = raw[1:]
    if market_flag not in ("0", "1"):
        no_data.append((code, "未知市场"))
        continue
    signals, name, df, merged, strokes, centrals, divergence, klines = analyze(code)
    if signals is None:
        no_data.append((code, "无数据"))
        print(f"[无数据] {code}")
        continue
    if signals:
        sig_names = "、".join(s[0] for s in signals)
        results.append((code, name, sig_names, df, merged, strokes, centrals, signals, divergence))
        print(f"[有信号] {code} ({name}): {sig_names}")
    else:
        no_signal.append((code, name))
        print(f"[无信号] {code} ({name})")

print(f"\n{'=' * 60}")
print(f"共检查 {len(raw_codes)} 只，有信号 {len(results)} 只")
if results:
    print(f"\n信号汇总:")
    for c, n, s, *_ in results:
        print(f"  {c} ({n}): {s}")

print(f"\n正在生成可视化图表...")
chart_dir = "chart_output"
for code, name, sig_names, df, merged, strokes, centrals, signals, divergence in results:
    sig_map = {"第一类买点": "B1", "第二类买点": "B2", "第三类买点": "B3",
               "第一类卖点": "S1", "第二类卖点": "S2", "第三类卖点": "S3"}
    sig_short = "_".join(sig_map.get(s.strip(), s.strip()) for s in sig_names.split("、"))
    fname = f"Chanlun_{today_str}_{code}_{sig_short}.png"
    try:
        plot_chart(code, name, "day", df, merged, strokes, centrals,
                   signals, divergence, output_dir=chart_dir, filename=fname)
    except Exception as e:
        print(f"  [{code}] 绘图失败: {e}")
print(f"图表已生成至 {chart_dir}/")
