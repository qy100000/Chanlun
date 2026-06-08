import sys, os, pickle, time
sys.path.insert(0, os.path.dirname(__file__))

import tkinter as tk
from tkinter import ttk, messagebox
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

from tdx_reader import read_day_file, read_5min_file, convert_5min_to_30min, get_stock_name
from merge import merge_klines
from fractal import mark_typings, TOP_TYPING, BOTTOM_TYPING
from stroke import generate_strokes, DIR_UP, DIR_DOWN
from trend_central import divide_trend_central, mark_trend_type, TREND_UP, TREND_DOWN, CONSOLIDATION
from divergence import find_latest_divergence, TOP_DIVERGENCE, BOTTOM_DIVERGENCE
from trade_signal import check_signals, SIGNAL_BUY1, SIGNAL_SELL1, SIGNAL_BUY2, SIGNAL_SELL2, SIGNAL_BUY3, SIGNAL_SELL3

plt.rcParams["font.sans-serif"] = ["SimHei"]
plt.rcParams["axes.unicode_minus"] = False

DAYS = 250
DAYS_30MIN = 1200
DAYS_5MIN = 8000
CACHE_EXPIRY = 86400

PERIODS = {"日线": "day", "30分钟": "30min", "5分钟": "5min"}
PERIOD_LABELS = {v: k for k, v in PERIODS.items()}

CACHE_DIR = os.path.join(os.path.dirname(__file__), "cache")

SIGNAL_COLORS = {
    SIGNAL_BUY1: "#d32f2f", SIGNAL_BUY2: "#f57c00", SIGNAL_BUY3: "#fbc02d",
    SIGNAL_SELL1: "#388e3c", SIGNAL_SELL2: "#1976d2", SIGNAL_SELL3: "#0097a7",
}
SIGNAL_LABELS = {
    SIGNAL_BUY1: "B1", SIGNAL_BUY2: "B2", SIGNAL_BUY3: "B3",
    SIGNAL_SELL1: "S1", SIGNAL_SELL2: "S2", SIGNAL_SELL3: "S3",
}
SIGNAL_NAMES = {
    SIGNAL_BUY1: "第一类买点", SIGNAL_BUY2: "第二类买点", SIGNAL_BUY3: "第三类买点",
    SIGNAL_SELL1: "第一类卖点", SIGNAL_SELL2: "第二类卖点", SIGNAL_SELL3: "第三类卖点",
}


def calc_macd(df, short=12, long_=26, m=9):
    df = df.copy()
    df["ema_12"] = df["close"].ewm(span=short, adjust=False).mean()
    df["ema_26"] = df["close"].ewm(span=long_, adjust=False).mean()
    df["dif"] = df["ema_12"] - df["ema_26"]
    df["dea"] = df["dif"].ewm(span=m, adjust=False).mean()
    df["macd"] = 2 * (df["dif"] - df["dea"])
    return df


def build_klines(df):
    klines = []
    for idx, (_, row) in enumerate(df.iterrows()):
        klines.append({
            "index": idx, "date": row["date"],
            "open": row["open"], "high": row["high"],
            "low": row["low"], "close": row["close"],
            "volume": row.get("volume", 0), "amount": row.get("amount", 0),
            "starttime": row["date"], "endtime": row["date"],
            "start_idx": idx, "end_idx": idx, "count": 1,
            "direction": 0, "typing": 0, "is_merge": 0,
            "macd": row.get("macd", 0), "dif": row.get("dif", 0), "dea": row.get("dea", 0),
        })
    return klines


def analyze_stock(code, period="day"):
    name = get_stock_name(code)
    if period == "5min":
        df = read_5min_file(code)
        if df is None or len(df) == 0:
            raise FileNotFoundError(f"未找到 {code} 的5分钟数据")
        df = df.tail(min(DAYS_5MIN, len(df))).reset_index(drop=True)
    elif period == "30min":
        df5 = read_5min_file(code)
        if df5 is None or len(df5) == 0:
            raise FileNotFoundError(f"未找到 {code} 的5分钟数据")
        df = convert_5min_to_30min(df5)
        if df is None or len(df) == 0:
            raise ValueError("5分钟数据转30分钟失败")
        df = df.tail(min(DAYS_30MIN, len(df))).reset_index(drop=True)
    else:
        df = read_day_file(code)
        if df is None or len(df) == 0:
            raise FileNotFoundError(f"未找到 {code} 的数据文件")
        df = df.tail(min(DAYS, len(df))).reset_index(drop=True)
    df = calc_macd(df)
    if len(df) < 60:
        raise ValueError(f"数据不足 (仅{len(df)}条), 至少需要60条K线")

    klines = build_klines(df)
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

    return {
        "code": code, "name": name, "kdf": df,
        "merged": merged, "strokes": strokes, "centrals": centrals,
        "signals": signals, "divergence_type": divergence_type, "time": time.time(),
    }


class ChanlunGUI:
    def __init__(self):
        self.cache_dir = CACHE_DIR
        os.makedirs(self.cache_dir, exist_ok=True)
        self._clean_cache()

        self.window = tk.Tk()
        self.window.title("缠论分析系统 - TDX本地数据")
        self.window.geometry("1300x860")
        self.window.minsize(900, 600)

        top = ttk.Frame(self.window)
        top.pack(fill=tk.X, padx=10, pady=8)

        ttk.Label(top, text="股票代码:", font=("Microsoft YaHei", 11)).pack(side=tk.LEFT)
        self.code_var = tk.StringVar()
        self.entry = ttk.Entry(top, textvariable=self.code_var, width=12, font=("Consolas", 11))
        self.entry.pack(side=tk.LEFT, padx=5)
        self.entry.bind("<Return>", self.analyze)

        ttk.Button(top, text="分析(F5)", command=self.analyze).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="清空", command=self.clear).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="清除缓存", command=self._clean_cache_gui).pack(side=tk.LEFT, padx=2)

        ttk.Label(top, text="周期:", font=("Microsoft YaHei", 11)).pack(side=tk.LEFT, padx=(10, 0))
        self.period_var = tk.StringVar(value="日线")
        self.period_cb = ttk.Combobox(top, textvariable=self.period_var,
                                       values=list(PERIODS.keys()), width=8, font=("Microsoft YaHei", 10),
                                       state="readonly")
        self.period_cb.pack(side=tk.LEFT, padx=3)

        self.info_var = tk.StringVar(value="就绪")
        ttk.Label(top, textvariable=self.info_var, font=("Microsoft YaHei", 10),
                  foreground="#555").pack(side=tk.RIGHT, padx=10)

        sig_frame = ttk.Frame(self.window)
        sig_frame.pack(fill=tk.X, padx=10, pady=(0, 5))
        self.sig_text = tk.Text(sig_frame, height=2, font=("Microsoft YaHei", 9),
                                state=tk.DISABLED, wrap=tk.WORD, fg="#333", bg="#f5f5f5",
                                relief=tk.FLAT, bd=1)
        self.sig_text.pack(fill=tk.X)

        self.chart_frame = ttk.Frame(self.window)
        self.chart_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 5))

        self.fig, self.ax = plt.subplots(figsize=(12, 8))
        self.ax.text(0.5, 0.5, "输入股票代码，点击「分析」查看缠论信号",
                     ha="center", va="center", fontsize=14, color="gray", transform=self.ax.transAxes)
        self.ax.axis("off")

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.chart_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self.toolbar = NavigationToolbar2Tk(self.canvas, self.chart_frame)
        self.toolbar.update()

        self.window.bind("<F5>", self.analyze)
        self.entry.focus()

    def _cache_path(self, code):
        period = PERIODS.get(self.period_var.get(), "day")
        return os.path.join(self.cache_dir, f"{code}_{period}.pkl")

    def _load_cache(self, code):
        path = self._cache_path(code)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "rb") as f:
                data = pickle.load(f)
            if time.time() - data["time"] > CACHE_EXPIRY:
                os.remove(path)
                return None
            return data
        except Exception:
            return None

    def _save_cache(self, data):
        os.makedirs(self.cache_dir, exist_ok=True)
        path = self._cache_path(data["code"])
        tmp = path + ".tmp"
        try:
            with open(tmp, "wb") as f:
                pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, path)
        except Exception:
            if os.path.exists(tmp):
                os.remove(tmp)

    def _clean_cache(self):
        if not os.path.isdir(self.cache_dir):
            return
        now = time.time()
        for fname in os.listdir(self.cache_dir):
            if not fname.endswith(".pkl"):
                continue
            path = os.path.join(self.cache_dir, fname)
            if now - os.path.getmtime(path) > CACHE_EXPIRY:
                try:
                    os.remove(path)
                except Exception:
                    pass

    def _clean_cache_gui(self):
        count = 0
        if os.path.isdir(self.cache_dir):
            for fname in os.listdir(self.cache_dir):
                if not fname.endswith(".pkl"):
                    continue
                try:
                    os.remove(os.path.join(self.cache_dir, fname))
                    count += 1
                except Exception:
                    pass
        self.info_var.set(f"已清除 {count} 个缓存文件")

    def analyze(self, event=None):
        code = self.code_var.get().strip()
        if not code:
            messagebox.showwarning("提示", "请输入股票代码")
            return

        self.entry.config(state=tk.DISABLED)
        self.window.update()

        period = PERIODS.get(self.period_var.get(), "day")
        period_label = self.period_var.get()

        cached = self._load_cache(code)
        if cached:
            self.info_var.set(f"读取缓存: {code} ...")
            self.window.update()
            result = cached
            self._plot(result)
            self._show_signals(result["signals"], result["divergence_type"],
                               result["strokes"], result["centrals"])
            self.info_var.set(f"[缓存] {code} {result['name']} {period_label} | "
                              f"{len(result['kdf'])}条  |  "
                              f"{len(result['strokes'])}笔  {len(result['centrals'])}中枢  "
                              f"{len(result['signals'])}信号")
            self.entry.config(state=tk.NORMAL)
            return

        self.info_var.set(f"正在分析 {code} ({period_label}) ...")
        self.window.update()

        try:
            result = analyze_stock(code, period)
            result["time"] = time.time()
            result["period"] = period
            self._save_cache(result)

            self._plot(result)
            self._show_signals(result["signals"], result["divergence_type"],
                               result["strokes"], result["centrals"])

            rng = f"{result['kdf'].iloc[0]['date']} ~ {result['kdf'].iloc[-1]['date']}"
            self.info_var.set(f"{code} {result['name']} {period_label} | {len(result['kdf'])}条 {rng} | "
                              f"{len(result['strokes'])}笔  {len(result['centrals'])}中枢  "
                              f"{len(result['signals'])}信号")

        except Exception as e:
            messagebox.showerror("分析错误", str(e))
            self.info_var.set(f"失败: {str(e)[:60]}")
        finally:
            self.entry.config(state=tk.NORMAL)

    def _plot(self, result):
        code, name = result["code"], result["name"]
        kdf = result["kdf"]
        merged = result["merged"]
        strokes = result["strokes"]
        centrals = result["centrals"]
        signals = result["signals"]
        divergence_type = result["divergence_type"]

        self.fig.clear()
        gs = self.fig.add_gridspec(4, 1, height_ratios=[3, 1, 1, 0.5], hspace=0.12)
        ax1 = self.fig.add_subplot(gs[0])
        ax2 = self.fig.add_subplot(gs[1], sharex=ax1)
        ax3 = self.fig.add_subplot(gs[2], sharex=ax1)
        axi = self.fig.add_subplot(gs[3])

        dates = kdf["date"].tolist()
        n = len(dates)
        w = 0.6

        for i, (_, r) in enumerate(kdf.iterrows()):
            c = "#e53935" if r["close"] >= r["open"] else "#43a047"
            ax1.bar(i, r["high"] - r["low"], bottom=r["low"], width=w*0.4, color=c, edgecolor=c, linewidth=0.5, zorder=2)
            body = abs(r["close"] - r["open"])
            bot = min(r["open"], r["close"])
            ax1.bar(i, body, bottom=bot, width=w, color=c, edgecolor=c, linewidth=0.5, zorder=3)

        if merged:
            for mk in merged:
                t = mk.get("typing", 0)
                if t not in (TOP_TYPING, BOTTOM_TYPING):
                    continue
                xi = mk.get("index")
                if xi is None or xi >= n:
                    continue
                y = mk["high"] if t == TOP_TYPING else mk["low"]
                if t == TOP_TYPING:
                    ax1.scatter(xi, y, color="#1565c0", s=90, marker="v", zorder=5)
                    ax1.annotate("▲", (xi, y), xytext=(0, 6), textcoords="offset points",
                                 ha="center", fontsize=10, color="#1565c0", fontweight="bold")
                else:
                    ax1.scatter(xi, y, color="#7b1fa2", s=90, marker="^", zorder=5)
                    ax1.annotate("▼", (xi, y), xytext=(0, -14), textcoords="offset points",
                                 ha="center", fontsize=10, color="#7b1fa2", fontweight="bold")

        if strokes and merged:
            for s in strokes:
                sm, em = s["start_merge_idx"], s["end_merge_idx"]
                if sm >= len(merged) or em >= len(merged):
                    continue
                si = merged[sm].get("start_idx", sm)
                ei = merged[em].get("end_idx", em)
                if si < n and ei < n:
                    xs = [si, ei]
                    ys = [s["low"], s["high"]] if s["direction"] == DIR_UP else [s["high"], s["low"]]
                    ax1.plot(xs, ys, color="#1976d2", linewidth=2, zorder=4)

        if centrals and strokes and merged:
            for tc in centrals:
                ss, es = tc["start_stroke_idx"], tc["end_stroke_idx"]
                if ss >= len(strokes) or es >= len(strokes):
                    continue
                sm0 = merged[strokes[ss]["start_merge_idx"]].get("start_idx", strokes[ss]["start_merge_idx"])
                em0 = merged[strokes[es]["end_merge_idx"]].get("end_idx", strokes[es]["end_merge_idx"])
                if sm0 < n and em0 < n:
                    rect = patches.Rectangle((sm0, tc["low"]), em0 - sm0, tc["high"] - tc["low"],
                                             linewidth=1.5, edgecolor="#e65100", facecolor="#e65100",
                                             alpha=0.12, zorder=1)
                    ax1.add_patch(rect)

        if signals and strokes and merged:
            ls = strokes[-1]
            em = ls["end_merge_idx"]
            xp = merged[em].get("end_idx", em) if em < len(merged) else n - 1
            for sig_name, _ in signals:
                color = SIGNAL_COLORS.get(sig_name, "#000")
                lbl = SIGNAL_LABELS.get(sig_name, "")
                yp = ls["high"] if "卖" in sig_name else ls["low"]
                if xp < n:
                    ax1.scatter(xp, yp, color=color, s=180, marker="*", zorder=6, edgecolors="white", linewidth=0.5)
                    ax1.annotate(lbl, (xp, yp), xytext=(12, 0), textcoords="offset points",
                                 ha="left", fontsize=13, color=color, fontweight="bold")

        ax1.set_ylabel("价格", fontsize=9)
        period_label = PERIOD_LABELS.get(result.get("period", "day"), "日线")
        ax1.set_title(f"{code} ({name}) - {period_label}  缠论分析", fontsize=13, fontweight="bold")
        ax1.grid(True, alpha=0.25)
        ax1.set_xlim(-1, n)

        step = max(1, n // 12)
        positions = list(range(0, n, step))
        labels = [dates[i] if i < n else "" for i in positions]
        ax1.tick_params(labelbottom=False)

        vc = ["#e53935" if kdf.iloc[i]["close"] >= kdf.iloc[i]["open"] else "#43a047" for i in range(n)]
        ax2.bar(range(n), kdf["volume"], color=vc, alpha=0.5, width=w)
        ax2.set_ylabel("成交量", fontsize=9)
        ax2.grid(True, alpha=0.25)
        ax2.tick_params(labelbottom=False)

        if "macd" in kdf.columns and "dif" in kdf.columns and "dea" in kdf.columns:
            macd = kdf["macd"].values
            mc = ["#e53935" if v >= 0 else "#43a047" for v in macd]
            ax3.bar(range(n), macd, color=mc, alpha=0.4, width=w, label="MACD")
            ax3.plot(range(n), kdf["dif"].values, color="#1565c0", linewidth=1, label="DIF")
            ax3.plot(range(n), kdf["dea"].values, color="#e53935", linewidth=1, label="DEA")
            ax3.axhline(0, color="#999", linewidth=0.5)
            ax3.legend(loc="upper left", fontsize=8, ncol=3)
        ax3.set_ylabel("MACD", fontsize=9)
        ax3.grid(True, alpha=0.25)
        ax3.set_xticks(positions)
        ax3.set_xticklabels(labels, rotation=45, fontsize=7)

        axi.axis("off")
        lines = [f"股票: {code} ({name})  数据: {dates[0]} ~ {dates[-1]}  共{n}条"]
        sd = ""
        if strokes:
            ls = strokes[-1]
            sd = f"当前第{ls['index']+1}笔 ({'向上' if ls['direction']==DIR_UP else '向下'})"
        lines.append(f"笔: {len(strokes)}笔 {sd}")
        lines.append(f"中枢: {len(centrals)}个")
        if centrals:
            lt = centrals[-1]
            tt = {TREND_UP: "上升趋势", TREND_DOWN: "下降趋势", CONSOLIDATION: "盘整"}.get(lt["trend_type"], "未知")
            lines.append(f"最新中枢: [{lt['low']:.2f}, {lt['high']:.2f}]  {tt}")
        if signals:
            lines.append("买卖点信号:")
            for sn, sd_ in signals:
                lines.append(f"  ★ {sn}: {sd_}")
        if divergence_type:
            dn = {TOP_DIVERGENCE: "顶背驰 ↑", BOTTOM_DIVERGENCE: "底背驰 ↓"}.get(divergence_type, "")
            lines.append(f"背驰: {dn}")
        axi.text(0.02, 0.5, "\n".join(lines), transform=axi.transAxes,
                 fontsize=10, verticalalignment="center",
                 bbox=dict(boxstyle="round,pad=0.5", facecolor="#fff9c4", alpha=0.85))

        self.fig.tight_layout()
        self.canvas.draw()

    def _show_signals(self, signals, divergence_type, strokes, centrals):
        self.sig_text.config(state=tk.NORMAL)
        self.sig_text.delete("1.0", tk.END)
        parts = []
        if signals:
            for sn, _ in signals:
                nm = SIGNAL_NAMES.get(sn, sn)
                parts.append(f"★ {nm}")
        if divergence_type == TOP_DIVERGENCE:
            parts.append("△ 顶背驰")
        elif divergence_type == BOTTOM_DIVERGENCE:
            parts.append("▽ 底背驰")
        if not parts:
            parts.append("— 当前无买卖点信号 —")
        self.sig_text.insert("1.0", "  |  ".join(parts))
        self.sig_text.config(state=tk.DISABLED)

    def clear(self):
        self.code_var.set("")
        self.info_var.set("已清空")
        self.sig_text.config(state=tk.NORMAL)
        self.sig_text.delete("1.0", tk.END)
        self.sig_text.config(state=tk.DISABLED)
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.text(0.5, 0.5, "输入股票代码，点击「分析」查看缠论信号",
                ha="center", va="center", fontsize=14, color="gray", transform=ax.transAxes)
        ax.axis("off")
        self.canvas.draw()
        self.entry.focus()

    def run(self):
        self.window.mainloop()


if __name__ == "__main__":
    ChanlunGUI().run()
