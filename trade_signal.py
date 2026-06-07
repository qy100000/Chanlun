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

def check_third_point(strokes, tc_low, tc_high, direction):
    """检查第三类买卖点
    B3: 向上离开中枢(high>tc_high)后, 向下回抽不进入(low>tc_low)
    S3: 向下离开中枢(low<tc_low)后, 向上回抽不进入(high<tc_high)
    """
    n = len(strokes)
    if n < 2:
        return None
    if direction == DIR_UP:
        for i in range(n - 1, 0, -1):
            prev_s = strokes[i - 1]
            s = strokes[i]
            if (prev_s["direction"] == DIR_UP and prev_s["high"] > tc_high
                    and s["direction"] == DIR_DOWN and s["low"] > tc_low):
                return (SIGNAL_BUY3, f"离开中枢({tc_low:.2f}~{tc_high:.2f})后回抽未回中枢")
    else:
        for i in range(n - 1, 0, -1):
            prev_s = strokes[i - 1]
            s = strokes[i]
            if (prev_s["direction"] == DIR_DOWN and prev_s["low"] < tc_low
                    and s["direction"] == DIR_UP and s["high"] < tc_high):
                return (SIGNAL_SELL3, f"离开中枢({tc_low:.2f}~{tc_high:.2f})后回抽未回中枢")
    return None

def check_second_point(strokes, tc_low, tc_high, div_direction):
    """检查第二类买卖点
    B2: 底背驰后, 向上离开中枢, 向下回抽不破中枢下轨(或支撑于下轨附近)
    S2: 顶背驰后, 向下离开中枢, 向上回抽不破中枢上轨(或受阻于上轨附近)
    """
    n = len(strokes)
    if n < 2:
        return None
    if div_direction == DIR_DOWN:
        if strokes[-1]["direction"] == DIR_DOWN:
            prev_up = strokes[-2]
            if prev_up["direction"] == DIR_UP and prev_up["high"] > tc_low:
                return (SIGNAL_BUY2, "底背驰后回抽未破中枢下轨")
    else:
        if strokes[-1]["direction"] == DIR_UP:
            prev_down = strokes[-2]
            if prev_down["direction"] == DIR_DOWN and prev_down["low"] < tc_high:
                return (SIGNAL_SELL2, "顶背驰后回抽未破中枢上轨")
    return None

def scan_divergence(strokes, ori_klines):
    """扫描所有同向笔对，找出底背驰或顶背驰"""
    bot_div = False
    top_div = False
    n = len(strokes)
    for j in range(n - 1, -1, -1):
        s_j = strokes[j]
        for i in range(j - 1, -1, -1):
            if strokes[i]["direction"] != s_j["direction"]:
                continue
            d = judge_divergence(strokes[i], s_j, ori_klines, s_j["direction"])
            if d == BOTTOM_DIVERGENCE:
                bot_div = True
            elif d == TOP_DIVERGENCE:
                top_div = True
    return bot_div, top_div

def check_signals(strokes, centrals, ori_klines, klines):
    signals = []

    if strokes is None or len(strokes) < 2:
        return signals

    last_stroke = strokes[-1]
    last_dir = last_stroke["direction"]

    last_div = None
    if len(strokes) >= 5:
        for i in range(len(strokes) - 3, -1, -1):
            if strokes[i]["direction"] == last_dir:
                d = judge_divergence(strokes[i], last_stroke, ori_klines, last_dir)
                if d != 0:
                    last_div = d
                    break

    if last_div == BOTTOM_DIVERGENCE:
        signals.append((SIGNAL_BUY1, "底背驰确认，趋势末端"))
    elif last_div == TOP_DIVERGENCE:
        signals.append((SIGNAL_SELL1, "顶背驰确认，趋势末端"))

    any_bot_div, any_top_div = False, False
    if len(strokes) >= 3:
        any_bot_div, any_top_div = scan_divergence(strokes, ori_klines)

    if centrals and len(centrals) > 0:
        last_tc = centrals[-1]
        if last_tc["trend_type_confirm"] == TT_CONFIRM:
            tc_low, tc_high = last_tc["low"], last_tc["high"]

            b3 = check_third_point(strokes, tc_low, tc_high, DIR_UP)
            s3 = check_third_point(strokes, tc_low, tc_high, DIR_DOWN)
            if b3:
                signals.append(b3)
            if s3:
                signals.append(s3)

            if any_bot_div:
                b2 = check_second_point(strokes, tc_low, tc_high, DIR_DOWN)
                if b2:
                    signals.append(b2)
            if any_top_div:
                s2 = check_second_point(strokes, tc_low, tc_high, DIR_UP)
                if s2:
                    signals.append(s2)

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
