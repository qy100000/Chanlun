DIR_UP = 1
DIR_DOWN = 2

NO_DIVERGENCE = 0
TOP_DIVERGENCE = 1
BOTTOM_DIVERGENCE = 2

DIV_THRESHOLD = 0.0

def calc_macd_stats(stroke, klines, direction):
    s = stroke["start_kline_idx"]
    e = stroke["end_kline_idx"]
    vals = [klines[i] for i in range(s, min(e + 1, len(klines))) if klines[i].get("macd", 0) != 0
            or klines[i].get("dif", 0) != 0]
    if not vals:
        return 0.0, 0.0

    macd_sum = sum(k.get("macd", 0) for k in vals)
    avg_macd = macd_sum / len(vals)

    if direction == DIR_UP:
        limit_dif = max(k.get("dif", 0) for k in vals)
    else:
        limit_dif = min(k.get("dif", 0) for k in vals)

    return avg_macd, limit_dif

def judge_divergence(stroke1, stroke2, ori_klines, direction):
    if stroke1["direction"] != direction or stroke2["direction"] != direction:
        return NO_DIVERGENCE

    if direction == DIR_UP:
        if stroke2["high"] <= stroke1["high"]:
            return NO_DIVERGENCE
    else:
        if stroke2["low"] >= stroke1["low"]:
            return NO_DIVERGENCE

    avg1, dif1 = calc_macd_stats(stroke1, ori_klines, direction)
    avg2, dif2 = calc_macd_stats(stroke2, ori_klines, direction)

    if direction == DIR_UP:
        if avg2 < avg1 * (1 - DIV_THRESHOLD) and dif2 < dif1:
            return TOP_DIVERGENCE
    else:
        if avg2 > avg1 * (1 + DIV_THRESHOLD) and dif2 > dif1:
            return BOTTOM_DIVERGENCE

    return NO_DIVERGENCE

def find_latest_divergence(strokes, ori_klines):
    if strokes is None or len(strokes) < 5:
        return NO_DIVERGENCE

    last = strokes[-1]
    direction = last["direction"]

    for i in range(len(strokes) - 3, -1, -1):
        if strokes[i]["direction"] == direction:
            div = judge_divergence(strokes[i], last, ori_klines, direction)
            if div != NO_DIVERGENCE:
                return div
    return NO_DIVERGENCE
