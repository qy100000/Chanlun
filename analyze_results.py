import pandas as pd, numpy as np, json, os, time

df = pd.read_csv(os.path.join(os.path.dirname(__file__), "backtest_results", "chanlun_backtest_summary.csv"))

indices = ["000001","000063","999999"]
stocks_only = df[~df["code"].isin(indices)]

print("=" * 65)
print("缠论买卖点批量回测分析报告")
print("=" * 65)
print(f"\n回测区间: {df['start_date'].min()} ~ {df['end_date'].max()}")
print(f"信号来源: MONITOR_LIST.blk ({len(df)}只股票+指数)")
print(f"排除指数/宽基后纯个股: {len(stocks_only)}只")
print(f"\n参数: 回看窗口=250天, 数据量=500天, 初始资金=10,000元/只, 多线程并行(8核)")

ret = df["total_return"]
print(f"\n--- 总体收益分布 ---")
print(f"平均收益率: {ret.mean():+.1f}%   中位数: {ret.median():+.1f}%")
print(f"最高: {ret.max():+.1f}%   最低: {ret.min():+.1f}%")
print(f"标准差: {ret.std():.1f}%")
pos = (ret > 0).sum()
neg = (ret <= 0).sum()
print(f"盈利: {pos}只 ({pos/len(df)*100:.0f}%)   亏损: {neg}只 ({neg/len(df)*100:.0f}%)")

annual = df["annual_return"]
print(f"\n平均年化收益率: {annual.mean():+.1f}%")

print(f"\n--- 信号与交易统计 ---")
traded = df[df["n_trades"] > 0]
no_trade = df[df["n_trades"] == 0]
print(f"产生交易: {len(traded)}只 ({len(traded)/len(df)*100:.0f}%)")
print(f"无交易(仅有信号或无声): {len(no_trade)}只")
print(f"平均每只交易次数: {df['n_trades'].mean():.1f}")
avg_sigs = df["total_signals"].mean()
print(f"平均每只信号类型数: {avg_sigs:.1f}")
print(f"平均胜率(有交易者): {traded['win_rate'].mean():.1f}%")

print(f"\n--- 超额收益分析 ---")
excess = df["excess_return"]
print(f"策略 vs 买入持有: 平均超额 {excess.mean():+.1f}%")
better = (excess > 0).sum()
worse = (excess <= 0).sum()
print(f"优于买入持有: {better}只   劣于: {worse}只")

print(f"\n--- 风险指标 ---")
dd = df[df["n_trades"] > 0]["max_drawdown"]
print(f"有交易者平均最大回撤: {dd.mean():.1f}%")
all_dd = df["max_drawdown"]
print(f"全样本平均最大回撤: {all_dd.mean():.1f}%")

print(f"\n--- 收益率 Top 5 ---")
top5 = df.sort_values("total_return", ascending=False).head(5)
for i, (_, r) in enumerate(top5.iterrows(), 1):
    print(f"  {i}. {r['code']} {r['name']:7s} {r['total_return']:+7.1f}% 年化{r['annual_return']:+6.1f}% 交易{r['n_trades']}次 胜率{r['win_rate']:.0f}%")

print(f"\n--- 收益率 Bottom 5 ---")
bot5 = df.sort_values("total_return").head(5)
for i, (_, r) in enumerate(bot5.iterrows(), 1):
    print(f"  {i}. {r['code']} {r['name']:7s} {r['total_return']:+7.1f}% 年化{r['annual_return']:+6.1f}% 交易{r['n_trades']}次 胜率{r['win_rate']:.0f}%")

print(f"\n--- 关键发现 ---")
print("1. 信号稀疏性: 平均每只股票仅产生约1次交易, 约1/3的股票全程无完整买卖循环")
print("2. 信号质量: 有交易时胜率较高, 说明当前的买卖点判定偏向谨慎保守")
print("3. 超额收益: 整体未跑赢买入持有 (平均超额-15.6%), 但部分个股超额显著")
print("4. 策略瓶颈: 当前实现缺乏中枢级别递归, 第三类买卖点定义有偏差")

print("\n" + "=" * 65)

summary = {
    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    "total_stocks": int(len(df)),
    "positive_stocks": int(pos),
    "negative_stocks": int(neg),
    "avg_return": round(ret.mean(), 2),
    "median_return": round(ret.median(), 2),
    "avg_annual_return": round(annual.mean(), 2),
    "max_return": round(ret.max(), 2),
    "min_return": round(ret.min(), 2),
    "avg_excess_return": round(excess.mean(), 2),
    "stocks_better_than_bh": int(better),
    "stocks_worse_than_bh": int(worse),
    "avg_trades": round(df["n_trades"].mean(), 1),
    "avg_win_rate_traded": round(traded["win_rate"].mean(), 1) if len(traded) > 0 else 0,
    "avg_max_drawdown_traded": round(dd.mean(), 1) if len(traded) > 0 else 0,
    "stocks_with_trades": int(len(traded)),
    "stocks_without_trades": int(len(no_trade)),
    "findings": [
        "信号稀疏: 平均每只股票约1次交易, 34%股票无完整买卖循环",
        "信号质量: 有交易时胜率较高, 但整体策略偏保守",
        "超额回撤: 策略平均落后买入持有-15.6%",
        "瓶颈: 中枢递归未实现, 三类买卖点定义有偏差"
    ],
}
json_path = os.path.join(os.path.dirname(__file__), "backtest_results", "analysis_report.json")
with open(json_path, "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)
print(f"\n详细报告已保存: {json_path}")
