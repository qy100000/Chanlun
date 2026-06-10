import matplotlib.pyplot as plt
import matplotlib.patches as patches
from datetime import datetime
import os
import numpy as np

plt.rcParams["font.sans-serif"] = ["SimHei"]
plt.rcParams["axes.unicode_minus"] = False

from fractal import TOP_TYPING, BOTTOM_TYPING
from trend_central import TREND_UP, TREND_DOWN, CONSOLIDATION
from trade_signal import (SIGNAL_BUY1, SIGNAL_SELL1, SIGNAL_BUY2, SIGNAL_SELL2,
                          SIGNAL_BUY3, SIGNAL_SELL3)

DIR_UP = 1
DIR_DOWN = 2

SIGNAL_COLORS = {
    SIGNAL_BUY1: "red",
    SIGNAL_BUY2: "orange",
    SIGNAL_BUY3: "gold",
    SIGNAL_SELL1: "green",
    SIGNAL_SELL2: "blue",
    SIGNAL_SELL3: "cyan",
}

def plot_chart(code, name, period, klines_df, merged, strokes, centrals,
               signals, divergence_type, output_dir="chart_output", filename=None):
    if klines_df is None or len(klines_df) < 10:
        print("数据不足，无法绘图")
        return

    fig = plt.figure(figsize=(16, 12))
    gs = fig.add_gridspec(4, 1, height_ratios=[3, 1, 1, 0.5])

    ax1 = fig.add_subplot(gs[0])
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax3 = fig.add_subplot(gs[2], sharex=ax1)
    ax_info = fig.add_subplot(gs[3])

    dates = klines_df["date"].tolist()
    x = list(range(len(dates)))
    x_dates = [datetime.strptime(d, "%Y-%m-%d") if isinstance(d, str) else datetime.strptime(str(d)[:10], "%Y-%m-%d") for d in dates]

    width = 0.6

    colors = ["red" if row["close"] >= row["open"] else "green" for _, row in klines_df.iterrows()]

    for i, (_, row) in enumerate(klines_df.iterrows()):
        color = "red" if row["close"] >= row["open"] else "green"
        ax1.bar(i, row["high"] - row["low"], bottom=row["low"], width=width * 0.4,
                color=color, edgecolor=color, linewidth=0.5, zorder=2)
        if row["close"] >= row["open"]:
            ax1.bar(i, row["close"] - row["open"], bottom=row["open"], width=width,
                    color="red", edgecolor="red", linewidth=0.5, zorder=3)
        else:
            ax1.bar(i, row["open"] - row["close"], bottom=row["close"], width=width,
                    color="green", edgecolor="green", linewidth=0.5, zorder=3)

    merged_idx_map = {}
    if merged:
        for mk in merged:
            if mk["typing"] in (TOP_TYPING, BOTTOM_TYPING):
                idx_in_ori = mk.get("index")
                if idx_in_ori is not None and idx_in_ori < len(dates):
                    merged_idx_map[idx_in_ori] = mk

    for ori_idx, mk in merged_idx_map.items():
        x_pos = ori_idx
        y_pos = mk["high"] if mk["typing"] == TOP_TYPING else mk["low"]
        if mk["typing"] == TOP_TYPING:
            ax1.scatter(x_pos, y_pos, color="blue", s=80, marker="v", zorder=5, label="_顶分型")
            ax1.annotate("▲", (x_pos, y_pos), textcoords="offset points",
                         xytext=(0, 5), ha="center", fontsize=10, color="blue", fontweight="bold")
        else:
            ax1.scatter(x_pos, y_pos, color="purple", s=80, marker="^", zorder=5, label="_底分型")
            ax1.annotate("▼", (x_pos, y_pos), textcoords="offset points",
                         xytext=(0, -12), ha="center", fontsize=10, color="purple", fontweight="bold")

    if strokes:
        for s in strokes:
            sm, em = s["start_merge_idx"], s["end_merge_idx"]
            if sm >= len(merged) or em >= len(merged):
                continue
            si = merged[sm].get("end_idx", sm)
            ei = merged[em].get("end_idx", em)
            if si < len(dates) and ei < len(dates):
                if s["direction"] == DIR_UP:
                    ax1.plot([si, ei], [s["low"], s["high"]], color="blue", linewidth=2, zorder=4)
                else:
                    ax1.plot([si, ei], [s["high"], s["low"]], color="blue", linewidth=2, zorder=4)

    if centrals:
        for tc in centrals:
            ss = tc["start_stroke_idx"]
            es = tc["end_stroke_idx"]
            if strokes and ss < len(strokes) and es < len(strokes):
                sm0 = merged[strokes[ss]["start_merge_idx"]].get("start_idx", strokes[ss]["start_merge_idx"])
                em0 = merged[strokes[es]["end_merge_idx"]].get("end_idx", strokes[es]["end_merge_idx"])
                if sm0 < len(dates) and em0 < len(dates):
                    rect = patches.Rectangle(
                        (sm0, tc["low"]), em0 - sm0, tc["high"] - tc["low"],
                        linewidth=1.5, edgecolor="orange", facecolor="orange", alpha=0.15, zorder=1
                    )
                    ax1.add_patch(rect)

    signal_labels = {
        SIGNAL_BUY1: "B1", SIGNAL_BUY2: "B2", SIGNAL_BUY3: "B3",
        SIGNAL_SELL1: "S1", SIGNAL_SELL2: "S2", SIGNAL_SELL3: "S3",
    }
    for sig_name, desc in signals:
        label = signal_labels.get(sig_name, "")
        color = SIGNAL_COLORS.get(sig_name, "black")
        if strokes:
            last_s = strokes[-1]
            em = last_s["end_merge_idx"]
            x_pos = merged[em].get("end_idx", em) if em < len(merged) else em
            y_pos = last_s["high"] if "卖" in sig_name else last_s["low"]
            if x_pos < len(dates):
                ax1.scatter(x_pos, y_pos, color=color, s=150, marker="*", zorder=6)
                ax1.annotate(label, (x_pos, y_pos), textcoords="offset points",
                             xytext=(10, 0), ha="left", fontsize=12, color=color, fontweight="bold")

    ax1.set_ylabel("价格")
    ax1.set_title(f"{code} ({name}) - {period}周期 缠论分析", fontsize=14, fontweight="bold")
    ax1.grid(True, alpha=0.3)
    ax1.set_xlim(-1, len(dates))

    tick_step = max(1, len(dates) // 20)
    tick_positions = list(range(0, len(dates), tick_step))
    tick_labels = [dates[i] if i < len(dates) else "" for i in tick_positions]
    ax1.tick_params(labelbottom=False)

    vol_colors = ["red" if klines_df.iloc[i]["close"] >= klines_df.iloc[i]["open"] else "green" for i in range(len(klines_df))]
    ax2.bar(x, klines_df["volume"] if "volume" in klines_df.columns else klines_df.get("amount", 0),
            color=vol_colors, alpha=0.6, width=width)
    ax2.set_ylabel("成交量")
    ax2.grid(True, alpha=0.3)
    ax2.tick_params(labelbottom=False)

    if "macd" in klines_df.columns and "dif" in klines_df.columns and "dea" in klines_df.columns:
        macd_val = klines_df["macd"].values
        dif_val = klines_df["dif"].values
        dea_val = klines_df["dea"].values

        macd_colors = ["red" if v >= 0 else "green" for v in macd_val]
        ax3.bar(x, macd_val, color=macd_colors, alpha=0.5, width=width, label="MACD")
        ax3.plot(x, dif_val, color="blue", linewidth=1, label="DIF")
        ax3.plot(x, dea_val, color="red", linewidth=1, label="DEA")
        ax3.axhline(y=0, color="gray", linestyle="-", linewidth=0.5)
        ax3.legend(loc="upper left", fontsize=8)
    ax3.set_ylabel("MACD")
    ax3.grid(True, alpha=0.3)
    ax3.set_xticks(tick_positions)
    ax3.set_xticklabels(tick_labels, rotation=45, fontsize=8)

    ax_info.axis("off")
    info_lines = [
        f"股票: {code} ({name})  周期: {period}  数据: {dates[0]} ~ {dates[-1]}",
        f"当前笔方向: {'向上' if strokes and strokes[-1]['direction'] == DIR_UP else '向下' if strokes else '无'} "
        f"(共{len(strokes)}笔)",
        f"走势中枢: {len(centrals)}个",
    ]
    if centrals:
        last_tc = centrals[-1]
        tc_type = {TREND_UP: "上升趋势", TREND_DOWN: "下降趋势", CONSOLIDATION: "盘整"}.get(
            last_tc["trend_type"], "未知")
        info_lines.append(f"最新中枢区间: [{last_tc['low']:.2f}, {last_tc['high']:.2f}]  类型: {tc_type}")
    if signals:
        info_lines.append("买卖点信号:")
        for sig_name, desc in signals:
            info_lines.append(f"  ★ {sig_name}: {desc}")
    if divergence_type:
        div_name = {1: "顶背驰 ↑", 2: "底背驰 ↓"}.get(divergence_type, "")
        info_lines.append(f"背驰信号: {div_name}")

    ax_info.text(0.02, 0.5, "\n".join(info_lines), transform=ax_info.transAxes,
                 fontsize=10, verticalalignment="center",
                 bbox=dict(boxstyle="round,pad=0.5", facecolor="lightyellow", alpha=0.8))

    plt.tight_layout()

    out_dir = os.path.join(os.path.dirname(__file__), output_dir)
    os.makedirs(out_dir, exist_ok=True)
    fname = filename if filename else f"{code}_{period}.png"
    fpath = os.path.join(out_dir, fname)
    plt.savefig(fpath, dpi=150, bbox_inches="tight")
    print(f"图表已保存: {fpath}")
    plt.close()
