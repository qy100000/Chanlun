from divergence import judge_divergence, TOP_DIVERGENCE, BOTTOM_DIVERGENCE
from trend_central import TREND_UP, TREND_DOWN, TT_CONFIRM

DIR_UP = 1
DIR_DOWN = 2

SIGNAL_NONE = "无"
SIGNAL_BUY1 = "第一类买点"
SIGNAL_SELL1 = "第一类卖点"
SIGNAL_BUY2 = "第二类买点"
SIGNAL_SELL2 = "第二类卖点"
SIGNAL_BUY3 = "第三类买点"
SIGNAL_SELL3 = "第三类卖点"

def check_signals(strokes, centrals, ori_klines, klines):
    signals = []

    if strokes is None or len(strokes) < 2:
        return signals

    last_stroke = strokes[-1]
    last_dir = last_stroke["direction"]

    div = None
    if len(strokes) >= 5:
        for i in range(len(strokes) - 3, -1, -1):
            if strokes[i]["direction"] == last_dir:
                d = judge_divergence(strokes[i], last_stroke, ori_klines, last_dir)
                if d != 0:
                    div = d
                    break

    if div == BOTTOM_DIVERGENCE:
        signals.append((SIGNAL_BUY1, "底背驰确认，趋势末端"))
    elif div == TOP_DIVERGENCE:
        signals.append((SIGNAL_SELL1, "顶背驰确认，趋势末端"))

    if centrals and len(centrals) > 0:
        last_tc = centrals[-1]
        if last_tc["trend_type_confirm"] == TT_CONFIRM:
            tc_low, tc_high = last_tc["low"], last_tc["high"]

            if last_stroke["direction"] == DIR_UP and last_stroke["high"] < tc_low:
                signals.append((SIGNAL_BUY3, f"笔离开中枢({tc_low:.2f}~{tc_high:.2f})后未回中枢区间"))
            elif last_stroke["direction"] == DIR_DOWN and last_stroke["low"] > tc_high:
                signals.append((SIGNAL_SELL3, f"笔离开中枢({tc_low:.2f}~{tc_high:.2f})后未回中枢区间"))

            if div == BOTTOM_DIVERGENCE:
                if len(strokes) >= 2:
                    prev = strokes[-2]
                    if prev["direction"] == DIR_UP:
                        if prev["high"] > tc_low and prev["high"] < tc_high:
                            signals.append((SIGNAL_BUY2, "底背驰后回抽未破中枢"))
            elif div == TOP_DIVERGENCE:
                if len(strokes) >= 2:
                    prev = strokes[-2]
                    if prev["direction"] == DIR_DOWN:
                        if prev["low"] > tc_low and prev["low"] < tc_high:
                            signals.append((SIGNAL_SELL2, "顶背驰后回抽未破中枢"))

    return signals

def get_trend_direction(centrals):
    if centrals is None or len(centrals) < 2:
        return 0
    up_count = sum(1 for tc in centrals if tc["trend_type"] == TREND_UP)
    down_count = sum(1 for tc in centrals if tc["trend_type"] == TREND_DOWN)
    if up_count > down_count:
        return TREND_UP
    elif down_count > up_count:
        return TREND_DOWN
    return 0
