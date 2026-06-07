from fractal import TOP_TYPING, BOTTOM_TYPING

DIR_UP = 1
DIR_DOWN = 2

def generate_strokes(merged, ori_klines):
    if merged is None or len(merged) < 3:
        return []

    for k in merged:
        k["stroke_idx"] = -1

    typing_positions = [(i, k) for i, k in enumerate(merged)
                        if k["typing"] in (TOP_TYPING, BOTTOM_TYPING)]

    if len(typing_positions) < 2:
        return []

    strokes = []
    for n in range(len(typing_positions) - 1):
        i1, k1 = typing_positions[n]
        i2, k2 = typing_positions[n + 1]

        if k1["typing"] == TOP_TYPING:
            direction = DIR_DOWN
            high = k1["high"]
            low = k2["low"]
        else:
            direction = DIR_UP
            high = k2["high"]
            low = k1["low"]

        vol = sum(merged[j].get("volume", 0) for j in range(i1, i2 + 1))
        amount = sum(merged[j].get("amount", 0) for j in range(i1, i2 + 1))
        count = sum(merged[j].get("count", 1) for j in range(i1, i2 + 1))

        stroke = {
            "index": n,
            "direction": direction,
            "high": high,
            "low": low,
            "volume": vol,
            "amount": amount,
            "count": count,
            "start_merge_idx": i1,
            "end_merge_idx": i2,
            "start_kline_idx": -1,
            "end_kline_idx": -1,
            "starttime": k1["date"],
            "endtime": k2["date"],
            "divergence": 0,
        }
        strokes.append(stroke)

    find_stroke_kline_idx(strokes, ori_klines)
    return strokes

def find_stroke_kline_idx(strokes, ori_klines):
    if ori_klines is None or len(ori_klines) == 0:
        return

    for stroke in strokes:
        start_time = stroke["starttime"]
        end_time = stroke["endtime"]
        direction = stroke["direction"]

        start_found = False
        for j, ok in enumerate(ori_klines):
            ok_date = ok["date"]
            if ok_date < start_time:
                continue
            if ok_date > end_time:
                break

            if direction == DIR_UP:
                if not start_found and abs(ok["low"] - stroke["low"]) < 0.001:
                    stroke["start_kline_idx"] = j
                    start_found = True
                if abs(ok["high"] - stroke["high"]) < 0.001:
                    stroke["end_kline_idx"] = j
            else:
                if not start_found and abs(ok["high"] - stroke["high"]) < 0.001:
                    stroke["start_kline_idx"] = j
                    start_found = True
                if abs(ok["low"] - stroke["low"]) < 0.001:
                    stroke["end_kline_idx"] = j

        if stroke["start_kline_idx"] == -1:
            stroke["start_kline_idx"] = 0
        if stroke["end_kline_idx"] == -1:
            stroke["end_kline_idx"] = len(ori_klines) - 1
