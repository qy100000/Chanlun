DIR_UP = 1
DIR_DOWN = 2

NO_DIVERGENCE = 0
TOP_DIVERGENCE = 1
BOTTOM_DIVERGENCE = 2

def judge_divergence(stroke1, stroke2, ori_klines, direction):
    if stroke1["direction"] != direction or stroke2["direction"] != direction:
        return NO_DIVERGENCE

    if direction == DIR_UP:
        if stroke2["high"] <= stroke1["high"] or stroke2["low"] <= stroke1["low"]:
            return NO_DIVERGENCE
    else:
        if stroke2["high"] >= stroke1["high"] or stroke2["low"] >= stroke1["low"]:
            return NO_DIVERGENCE

    def calc_macd_stats(stroke, klines):
        s = stroke["start_kline_idx"]
        e = stroke["end_kline_idx"]
        macd_sum = 0.0
        count = 0
        limit_dif = 0.0
        for i in range(s, min(e + 1, len(klines))):
            k = klines[i]
            macd_val = k.get("macd", 0)
            dif_val = k.get("dif", 0)
            if direction == DIR_UP:
                if macd_val > 0:
                    macd_sum += macd_val
                    count += 1
                limit_dif = max(limit_dif, dif_val)
            else:
                if macd_val < 0:
                    macd_sum += macd_val
                    count += 1
                limit_dif = min(limit_dif, dif_val)
        avg = macd_sum / count if count > 0 else 0.0
        return avg, limit_dif

    avg1, dif1 = calc_macd_stats(stroke1, ori_klines)
    avg2, dif2 = calc_macd_stats(stroke2, ori_klines)

    if direction == DIR_UP:
        if avg2 < avg1 and dif2 < dif1:
            return TOP_DIVERGENCE
    else:
        if avg2 > avg1 and dif2 > dif1:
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
