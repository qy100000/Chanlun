# 缠论分析系统

基于通达信(TDX)本地数据的缠论技术分析工具，自动识别分型、笔、走势中枢、背驰及三类买卖点，并提供 GUI 可视化界面和回测引擎。

## 功能

- **K线包含处理** — 自动合并包含关系的K线
- **分型识别** — 顶分型(▲)/底分型(▼)检测与过滤
- **笔划分** — 严格分型之间的笔连接，含K线索引映射
- **走势中枢** — 连续三笔重叠区间识别，趋势类型标记，中枢扩展合并
- **背驰判断** — MACD面积+极值DIF双重比较，顶底背驰检测
- **三类买卖点** — B1/S1(趋势背驰)、B2/S2(次级别回抽)、B3/S3(离开中枢回抽不进入)
- **GUI可视化** — Tkinter+matplotlib 交互式图表，缩放/平移/保存
- **回测引擎** — 多线程多股票回测，支持参数调优

## 环境要求

- Python 3.8+
- 依赖: `pandas`, `numpy`, `matplotlib`
- 通达信客户端数据位于 `C:\new_tdx\`

## 快速开始

```bash
# GUI 模式
python gui.py
# 输入股票代码(如 600150) 回车即可分析

# CLI 模式
python main.py -c 600150 -p day -d 250
```

## 数据源

读取通达信本地 `.day` 文件（32字节二进制格式）：

| 路径 | 说明 |
|------|------|
| `C:\new_tdx\vipdoc\sh\lday\sh{code}.day` | 沪市日线 |
| `C:\new_tdx\vipdoc\sz\lday\sz{code}.day` | 深市日线 |

股票名称自动从 `T0002\hq_cache\` 的 `.tnf` 缓存文件读取。

## 分析流程

```
TDX .day 文件
    ↓ read_day_file()
DataFrame(date,open,high,low,close,volume)
    ↓ calc_macd()
添加 MACD/DIF/DEA 指标
    ↓ build_kline_dict()
K线字典列表
    ↓ merge_klines()
包含关系处理后的合并K线
    ↓ mark_typings()
顶底分型标记
    ↓ generate_strokes()
笔连接
    ↓ divide_trend_central()
走势中枢识别 + 中枢扩展
    ↓ find_latest_divergence()
背驰检测
    ↓ check_signals()
三类买卖点 (B1/B2/B3/S1/S2/S3)
```

## 项目结构

| 文件 | 功能 |
|------|------|
| `gui.py` | Tkinter 图形界面，含缓存机制 |
| `tdx_reader.py` | 通达信数据读取层 |
| `merge.py` | K线包含处理 |
| `fractal.py` | 顶底分型识别 |
| `stroke.py` | 笔生成 |
| `trend_central.py` | 走势中枢 + 扩展合并 |
| `divergence.py` | MACD 背驰检测 |
| `trade_signal.py` | 三类买卖点信号 |
| `chanlun.py` | 分析链主控 |
| `visualizer.py` | matplotlib 图表输出 |
| `backtest_multi.py` | 多线程并行回测引擎 |
| `backtest_hs300.py` | 沪深300成分股回测 |

## 买卖点规则

| 信号 | 条件 |
|------|------|
| B1 | 底背驰确认，下降趋势末端 |
| S1 | 顶背驰确认，上升趋势末端 |
| B2 | B1之后向上突破中枢，回抽不破中枢下轨 |
| S2 | S1之后向下跌破中枢，回抽不破中枢上轨 |
| B3 | 向上离开中枢(high>tc_high)，回抽不进入(low>tc_high) |
| S3 | 向下离开中枢(low<tc_low)，回抽不进入(high<tc_low) |

## 缓存

GUI 自动缓存分析结果到 `cache/{code}.pkl`，24 小时后过期。可在界面点击「清除缓存」手动清理。

## License

MIT
