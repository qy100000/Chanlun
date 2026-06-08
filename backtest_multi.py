import sys, os, time, json
sys.path.insert(0, os.path.dirname(__file__))
import pandas as pd
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed
from tdx_reader import read_day_file, get_stock_name
from merge import merge_klines
from fractal import mark_typings
from stroke import generate_strokes
from trend_central import divide_trend_central, mark_trend_type
from divergence import find_latest_divergence
from trade_signal import check_signals

TDX_PATH = r"C:\new_tdx"
LOOKBACK = 250
INITIAL = 10000
DAYS = 500
MAX_WORKERS = 8

MACD_SHORT = 12
MACD_LONG = 26
MACD_SIGNAL = 9

MA_FILTER = 0
MA_SELL_FILTER = 0
VOLUME_FILTER = 0
SKIP_B3S3 = 0

def calc_macd(df, short=None, long_=None, m=None):
    if short is None:
        short = MACD_SHORT
    if long_ is None:
        long_ = MACD_LONG
    if m is None:
        m = MACD_SIGNAL
    df = df.copy()
    df["ema_12"] = df["close"].ewm(span=short, adjust=False).mean()
    df["ema_26"] = df["close"].ewm(span=long_, adjust=False).mean()
    df["dif"] = df["ema_12"] - df["ema_26"]
    df["dea"] = df["dif"].ewm(span=m, adjust=False).mean()
    df["macd"] = 2 * (df["dif"] - df["dea"])
    return df

def klines_from_df(df):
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
    return klines

def run_analysis(df_slice):
    klines = klines_from_df(df_slice)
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
    return signals, len(strokes), len(centrals)

def backtest_single(code, market):
    df = read_day_file(code)
    if df is None or len(df) < LOOKBACK + 50:
        return None

    df = df.tail(DAYS).reset_index(drop=True)
    df = calc_macd(df)

    cash = INITIAL
    position = 0.0
    trades = []
    prev_sig_set = set()
    entry_price = 0.0
    equity_curve = []

    for i in range(LOOKBACK, len(df)):
        window = df.iloc[i - LOOKBACK:i + 1].reset_index(drop=True)
        try:
            signals, n_strokes, n_centrals = run_analysis(window)
        except:
            continue

        sig_set = set(s[0] for s in signals)
        new_sigs = sig_set - prev_sig_set

        for sig_name in new_sigs:
            if SKIP_B3S3 and "第三类" in sig_name:
                continue
            date = window.iloc[-1]["date"]
            price = window.iloc[-1]["close"]

            if VOLUME_FILTER > 0:
                avg_vol = df.iloc[i - 20:i]["volume"].mean()
                if df.iloc[i]["volume"] < avg_vol * VOLUME_FILTER:
                    continue

            if "买" in sig_name and cash > 0:
                if MA_FILTER > 0:
                    ma = window["close"].rolling(MA_FILTER).mean().iloc[-1]
                    if price < ma:
                        continue
                shares = int(cash / price / 100) * 100
                if shares > 0:
                    cost = shares * price
                    cash -= cost
                    position = shares
                    entry_price = price
                    trades.append(dict(date=date, type="买入", signal=sig_name,
                                       price=price, shares=shares, amount=cost,
                                       balance=cash, value=cash + position * price))
            elif "卖" in sig_name and position > 0:
                if MA_SELL_FILTER > 0:
                    ma = window["close"].rolling(MA_SELL_FILTER).mean().iloc[-1]
                    if price > ma:
                        continue
                proceeds = position * price
                profit = proceeds - position * entry_price
                cash += proceeds
                trades.append(dict(date=date, type="卖出", signal=sig_name,
                                   price=price, shares=position, amount=proceeds,
                                   profit=profit, profit_pct=profit / (position * entry_price) * 100 if entry_price else 0,
                                   balance=cash, value=cash))
                position = 0.0
                entry_price = 0.0

        prev_sig_set = sig_set
        total_value = cash + position * df.iloc[i]["close"]
        equity_curve.append({"date": df.iloc[i]["date"], "value": total_value})

    last_close = df.iloc[-1]["close"]
    last_date = df.iloc[-1]["date"]
    if position > 0:
        proceeds = position * last_close
        profit = proceeds - position * entry_price
        cash += proceeds
        trades.append(dict(date=last_date, type="平仓", signal="期末平仓",
                           price=last_close, shares=position, amount=proceeds,
                           profit=profit, profit_pct=profit / (position * entry_price) * 100 if entry_price else 0,
                           balance=cash, value=cash))
        position = 0.0

    final_value = cash
    total_return = (final_value - INITIAL) / INITIAL * 100

    buy_hold_return = (df.iloc[-1]["close"] - df.iloc[LOOKBACK]["open"]) / df.iloc[LOOKBACK]["open"] * 100
    excess_return = total_return - buy_hold_return

    n_trades = len([t for t in trades if t["type"] in ("卖出", "平仓")])
    win_trades = [t for t in trades if t["type"] == "卖出" and t.get("profit", 0) > 0]
    loss_trades = [t for t in trades if t["type"] == "卖出" and t.get("profit", 0) <= 0]
    win_rate = len(win_trades) / n_trades * 100 if n_trades > 0 else 0

    avg_win = np.mean([t["profit"] for t in win_trades]) if win_trades else 0
    avg_loss = abs(np.mean([t["profit"] for t in loss_trades])) if loss_trades else 0
    profit_factor = abs(sum(t["profit"] for t in win_trades) / sum(abs(t["profit"]) for t in loss_trades)) if loss_trades and sum(abs(t["profit"]) for t in loss_trades) > 0 else float('inf')

    peak = INITIAL
    max_dd = 0
    for p in equity_curve:
        v = p["value"]
        if v > peak:
            peak = v
        dd = (peak - v) / peak * 100
        if dd > max_dd:
            max_dd = dd

    n_years = (len(df) - LOOKBACK) / 245
    annual_return = ((1 + total_return / 100) ** (1 / n_years) - 1) * 100 if n_years > 0 else 0

    return {
        "code": code,
        "name": get_stock_name(code) or "",
        "total_return": round(total_return, 2),
        "annual_return": round(annual_return, 2),
        "buy_hold_return": round(buy_hold_return, 2),
        "excess_return": round(excess_return, 2),
        "n_trades": n_trades,
        "n_buy_signals": len([t for t in trades if "买" in t.get("signal", "")]),
        "win_rate": round(win_rate, 1),
        "avg_win": round(avg_win, 0),
        "avg_loss": round(avg_loss, 0),
        "profit_factor": round(profit_factor, 2),
        "max_drawdown": round(max_dd, 2),
        "total_signals": len(set(t["signal"] for t in trades)),
        "start_date": df.iloc[LOOKBACK]["date"],
        "end_date": last_date,
    }

def load_stock_list():
    blk_path = os.path.join(TDX_PATH, "T0002", "blocknew", "MONITOR_LIST.blk")
    if not os.path.exists(blk_path):
        print(f"[错误] 未找到监控列表文件: {blk_path}")
        return []
    with open(blk_path, "rb") as f:
        data = f.read().decode("gbk")
    raw_codes = [c.strip() for c in data.strip().split("\r\n") if c.strip()]
    stocks = []
    for raw in raw_codes:
        flag = raw[0]
        code = raw[1:]
        market_str = "sh" if flag == "1" else "sz"
        fpath = os.path.join(TDX_PATH, "vipdoc", market_str, "lday", f"{market_str}{code}.day")
        if os.path.exists(fpath) and os.path.getsize(fpath) >= (LOOKBACK + 50) * 32:
            stocks.append((code, market_str))
    return stocks

def main():
    print("=" * 70)
    print("缠论多股票批量回测")
    print(f"参数: 回看窗口={LOOKBACK}天, 数据量={DAYS}天, 初始资金={INITIAL:,}元, 过滤B3S3={SKIP_B3S3}")
    print("=" * 70)

    stocks = load_stock_list()
    print(f"监控列表共 {len(stocks)} 只股票满足数据要求\n")

    results = []
    start_time = time.time()

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        fut_map = {executor.submit(backtest_single, code, mkt): (code, mkt) for code, mkt in stocks}

        done = 0
        total = len(fut_map)
        for fut in as_completed(fut_map):
            done += 1
            code, mkt = fut_map[fut]
            try:
                r = fut.result()
                if r:
                    results.append(r)
                    pct = r["total_return"]
                    tag = "+" if pct > 0 else "-"
                    print(f"[{done}/{total}] {code} ({r['name']:6s})  收益={pct:+.1f}%  交易={r['n_trades']}次  胜率={r['win_rate']:.0f}%  ({tag})")
                else:
                    print(f"[{done}/{total}] {code}  数据不足，跳过")
            except Exception as e:
                print(f"[{done}/{total}] {code}  失败: {e}")

    elapsed = time.time() - start_time

    if not results:
        print("\n无有效回测结果")
        return

    df_r = pd.DataFrame(results)
    df_r = df_r.sort_values("total_return", ascending=False).reset_index(drop=True)

    print("\n" + "=" * 100)
    print(f"{'排名':>4} {'代码':>6} {'名称':>8} {'总收益%':>8} {'年化%':>7} {'买入持有%':>9} {'超额%':>7} {'交易':>4} {'胜率%':>6} {'盈亏比':>7} {'最大回撤%':>10}")
    print("=" * 100)
    for idx, row in df_r.iterrows():
        print(f"{idx+1:>4} {row['code']:>6} {row['name']:>8} {row['total_return']:>+7.1f}% {row['annual_return']:>+6.1f}% {row['buy_hold_return']:>+8.1f}% {row['excess_return']:>+6.1f}% {row['n_trades']:>4} {row['win_rate']:>5.1f}% {row['profit_factor']:>7.2f} {row['max_drawdown']:>9.1f}%")

    print("\n" + "=" * 100)
    mean_r = df_r["total_return"].mean()
    median_r = df_r["total_return"].median()
    positive = len(df_r[df_r["total_return"] > 0])
    negative = len(df_r[df_r["total_return"] <= 0])
    print(f"汇总 (共{len(df_r)}只):")
    print(f"  平均收益率: {mean_r:+.1f}%  中位数: {median_r:+.1f}%")
    print(f"  盈利股票: {positive}只 ({positive/len(df_r)*100:.0f}%)  亏损股票: {negative}只")
    print(f"  平均年化: {df_r['annual_return'].mean():+.1f}%")
    print(f"  平均超额收益: {df_r['excess_return'].mean():+.1f}%")
    print(f"  平均交易次数: {df_r['n_trades'].mean():.0f}  平均胜率: {df_r['win_rate'].mean():.1f}%")
    print(f"  平均盈亏比: {df_r['profit_factor'].mean():.1f}  平均最大回撤: {df_r['max_drawdown'].mean():.1f}%")
    print(f"  总耗时: {elapsed:.0f}秒 ({elapsed/60:.1f}分钟)")

    out_dir = os.path.join(os.path.dirname(__file__), "backtest_results")
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, "chanlun_backtest_summary.csv")
    df_r.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"\n结果已保存: {csv_path}")

    summary = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "params": {"lookback": LOOKBACK, "days": DAYS, "initial": INITIAL},
        "total_stocks": len(df_r),
        "positive_stocks": int(positive),
        "negative_stocks": int(negative),
        "avg_return": round(mean_r, 2),
        "median_return": round(median_r, 2),
        "avg_annual_return": round(df_r['annual_return'].mean(), 2),
        "avg_excess_return": round(df_r['excess_return'].mean(), 2),
        "avg_win_rate": round(df_r['win_rate'].mean(), 1),
        "avg_trades": round(df_r['n_trades'].mean(), 1),
        "avg_profit_factor": round(df_r['profit_factor'].mean(), 2),
        "avg_max_drawdown": round(df_r['max_drawdown'].mean(), 2),
        "elapsed_seconds": round(elapsed, 0),
    }
    json_path = os.path.join(out_dir, "summary.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    return df_r

if __name__ == "__main__":
    main()
