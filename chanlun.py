import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import pandas as pd
import numpy as np

from tdx_reader import read_day_file, read_5min_file, get_stock_name, convert_5min_to_30min
from merge import merge_klines, build_kline_dict
from fractal import mark_typings, TOP_TYPING, BOTTOM_TYPING
from stroke import generate_strokes
from trend_central import divide_trend_central, mark_trend_type
from divergence import find_latest_divergence
from trade_signal import check_signals, get_trend_direction
from visualizer import plot_chart

DIR_UP = 1
DIR_DOWN = 2

def calc_macd(df, short=12, long_=26, m=9):
    df = df.copy()
    df["ema_12"] = df["close"].ewm(span=short, adjust=False).mean()
    df["ema_26"] = df["close"].ewm(span=long_, adjust=False).mean()
    df["dif"] = df["ema_12"] - df["ema_26"]
    df["dea"] = df["dif"].ewm(span=m, adjust=False).mean()
    df["macd"] = 2 * (df["dif"] - df["dea"])
    return df

def analyze(code, period="day", days=500):
    name = get_stock_name(code)
    if not name:
        name = ""

    if period == "day":
        df = read_day_file(code)
    elif period == "5min":
        df = read_5min_file(code)
    elif period == "30min":
        df5 = read_5min_file(code)
        df = convert_5min_to_30min(df5)
    else:
        print(f"不支持的周期: {period}")
        return

    if df is None or len(df) == 0:
        print(f"未找到 {code} 的{period}数据")
        return

    df = df.tail(min(days, len(df))).reset_index(drop=True)
    df = calc_macd(df)

    klines = []
    for idx, (_, row) in enumerate(df.iterrows()):
        klines.append({
            "index": idx,
            "date": row["date"],
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row.get("volume", 0),
            "amount": row.get("amount", 0),
            "starttime": row["date"],
            "endtime": row["date"],
            "start_idx": idx,
            "end_idx": idx,
            "count": 1,
            "direction": 0,
            "typing": 0,
            "is_merge": 0,
            "macd": row.get("macd", 0),
            "dif": row.get("dif", 0),
            "dea": row.get("dea", 0),
        })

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

    divergence_type = find_latest_divergence(strokes, klines)

    signals = check_signals(strokes, centrals, klines, klines)

    trend_dir = get_trend_direction(centrals)

    print(f"\n股票: {code} ({name})  周期: {period}")
    print(f"数据: {df.iloc[0]['date']} ~ {df.iloc[-1]['date']} 共{len(df)}条")
    print(f"\n===== 缠论分析结果 =====")
    print(f"\n笔结构: 共{len(strokes)}笔", end="")
    if strokes:
        last_s = strokes[-1]
        dir_str = "向上" if last_s["direction"] == DIR_UP else "向下"
        print(f"，当前第{last_s['index'] + 1}笔 ({dir_str})")
    else:
        print()

    print(f"走势中枢: {len(centrals)}个")
    if centrals:
        last_tc = centrals[-1]
        tc_type = {1: "上升趋势", 2: "下降趋势", 3: "盘整"}.get(last_tc["trend_type"], "未知")
        print(f"最新中枢区间: [{last_tc['low']:.2f}, {last_tc['high']:.2f}]  类型: {tc_type}")
        if last_tc["trend_type_confirm"] == 1:
            print(f"中枢状态: 已确认")
        else:
            print(f"中枢状态: 未确认")

    print(f"\n{'=' * 60}")
    print(f"{'买卖点':<16}{'信号':<8}{'说明'}")
    print(f"{'=' * 60}")

    has_signal = False
    all_signals = ["第一类买点", "第二类买点", "第三类买点",
                   "第一类卖点", "第二类卖点", "第三类卖点"]

    sig_dict = {s[0]: s[1] for s in signals}

    for sig_name in all_signals:
        found = sig_name in sig_dict
        signal_char = "[有]" if found else "[无]"
        desc = sig_dict[sig_name] if found else "无"
        print(f"{sig_name:<12}{signal_char:<8}{desc}")
        if found:
            has_signal = True

    div_char = {1: "顶背驰", 2: "底背驰"}
    print(f"\n背驰信号:")
    print(f"{'顶背驰':<12}{'[有]' if divergence_type == 1 else '[无]':<8}{'出现！' if divergence_type == 1 else '无'}")
    print(f"{'底背驰':<12}{'[有]' if divergence_type == 2 else '[无]':<8}{'出现！' if divergence_type == 2 else '无'}")

    if has_signal or divergence_type != 0:
        tips = []
        if divergence_type == 2:
            tips.append("底背驰")
        if divergence_type == 1:
            tips.append("顶背驰")
        for sig_name in all_signals[:3]:
            if sig_name in sig_dict:
                tips.append(sig_name[:4])
        for sig_name in all_signals[3:]:
            if sig_name in sig_dict:
                tips.append(sig_name[:4])

        print(f"\n{'=' * 60}")
        if tips:
            print(f"结论: 今日出现{' + '.join(tips)}信号{'，建议关注' if any('买' in t for t in tips) else '，建议谨慎'}")
        else:
            print(f"结论: 无明显买卖点信号")

    plot_chart(code, name, period, df, merged, strokes, centrals,
               signals, divergence_type)

    return {
        "code": code,
        "name": name,
        "period": period,
        "klines": df,
        "merged": merged,
        "strokes": strokes,
        "centrals": centrals,
        "signals": signals,
        "divergence": divergence_type,
    }
