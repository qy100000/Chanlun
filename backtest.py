import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import pandas as pd
from tdx_reader import read_day_file, get_stock_name
from merge import merge_klines
from fractal import mark_typings
from stroke import generate_strokes
from trend_central import divide_trend_central, mark_trend_type
from divergence import find_latest_divergence
from trade_signal import check_signals

def calc_macd(df, short=12, long_=26, m=9):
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

code = "600150"
df = read_day_file(code)
name = get_stock_name(code) or ""

df = df.tail(500).reset_index(drop=True)
df = calc_macd(df)

INITIAL = 10000
LOOKBACK = 250

cash = INITIAL
position = 0.0
trades = []
prev_sig_set = set()
entry_price = 0.0

for i in range(LOOKBACK, len(df)):
    window = df.iloc[i - LOOKBACK:i + 1].reset_index(drop=True)
    signals, n_strokes, n_centrals = run_analysis(window)
    sig_set = set(s[0] for s in signals)
    new_sigs = sig_set - prev_sig_set

    for sig_name in new_sigs:
        date = window.iloc[-1]["date"]
        price = window.iloc[-1]["close"]

        if "买" in sig_name and cash > 0:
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
            proceeds = position * price
            profit = proceeds - position * entry_price
            cash += proceeds
            trades.append(dict(date=date, type="卖出", signal=sig_name,
                               price=price, shares=position, amount=proceeds,
                               profit=profit, profit_pct=profit / (position * entry_price) * 100,
                               balance=cash, value=cash))
            position = 0.0
            entry_price = 0.0

    prev_sig_set = sig_set

last_price = df.iloc[-1]["close"]
if position > 0:
    proceeds = position * last_price
    profit = proceeds - position * entry_price
    cash += proceeds
    trades.append(dict(date=df.iloc[-1]["date"], type="平仓", signal="期末平仓",
                       price=last_price, shares=position, amount=proceeds,
                       profit=profit, profit_pct=profit / (position * entry_price) * 100,
                       balance=cash, value=cash))
    position = 0.0

total = cash
pnl = total - INITIAL
pnl_pct = pnl / INITIAL * 100

print(f"\n{'=' * 60}")
print(f"股票: {code} ({name})")
print(f"回测区间: {df.iloc[LOOKBACK]['date']} ~ {df.iloc[-1]['date']}")
print(f"初始资金: {INITIAL:,} 元")
print(f"最终资产: {total:,.2f} 元")
print(f"总收益: {pnl:+,.2f} 元 ({pnl_pct:+.2f}%)")
print(f"交易次数: {len(trades)}")
print(f"\n交易明细:")
print(f"{'=' * 60}")
for t in trades:
    line = f"[{t['date']}] {t['type']:　<4} {t['signal']:　<6} 价格:{t['price']:.2f} "
    if t['type'] == '买入':
        line += f"股数:{t['shares']} 金额:{t['amount']:,.2f} 余额:{t['balance']:,.2f}"
    elif t['type'] == '卖出':
        line += f"收益:{t['profit']:+,.2f}({t['profit_pct']:+.2f}%) 余额:{t['balance']:,.2f}"
    elif t['type'] == '平仓':
        line += f"收益:{t['profit']:+,.2f}({t['profit_pct']:+.2f}%) 余额:{t['balance']:,.2f}"
    print(line)

buy_hold_pnl = (df.iloc[-1]["close"] - df.iloc[LOOKBACK]["open"]) / df.iloc[LOOKBACK]["open"] * 100
print(f"\n同期买入持有收益: {buy_hold_pnl:+.2f}%")
print(f"策略超额收益: {pnl_pct - buy_hold_pnl:+.2f}%")
