TREND_UP = 1
TREND_DOWN = 2
CONSOLIDATION = 3
TT_NOT_CONFIRM = 0
TT_CONFIRM = 1
TC_INVALID = 2

DIR_UP = 1
DIR_DOWN = 2

def calc_overlap(s1, s2, s3):
    low_max = max(s1["low"], s2["low"], s3["low"])
    high_min = min(s1["high"], s2["high"], s3["high"])
    if low_max < high_min:
        return low_max, high_min
    return None

def divide_trend_central(strokes):
    if strokes is None or len(strokes) < 3:
        return []

    centrals = []
    i = 0
    while i < len(strokes) - 2:
        overlap = calc_overlap(strokes[i], strokes[i + 1], strokes[i + 2])
        if overlap is not None:
            low, high = overlap
            highest = max(strokes[i]["high"], strokes[i + 1]["high"], strokes[i + 2]["high"])
            lowest = min(strokes[i]["low"], strokes[i + 1]["low"], strokes[i + 2]["low"])
            centrals.append({
                "index": len(centrals),
                "start_stroke_idx": i,
                "end_stroke_idx": i + 2,
                "high": high,
                "low": low,
                "highest": highest,
                "lowest": lowest,
                "trend_type": CONSOLIDATION,
                "trend_type_confirm": TT_CONFIRM if (i + 2) < len(strokes) - 2 else TT_NOT_CONFIRM,
            })
            i += 3
        else:
            i += 1

    return centrals

def judge_tc_relation(front, back):
    if back["high"] > front["high"] and back["low"] > front["low"]:
        return 1
    if back["high"] < front["high"] and back["low"] < front["low"]:
        return 2
    return 0

def mark_trend_type(centrals):
    if centrals is None or len(centrals) < 2:
        return

    for i in range(1, len(centrals)):
        r = judge_tc_relation(centrals[i - 1], centrals[i])
        if r == 1:
            centrals[i]["trend_type"] = TREND_UP
        elif r == 2:
            centrals[i]["trend_type"] = TREND_DOWN
        else:
            centrals[i]["trend_type"] = CONSOLIDATION
