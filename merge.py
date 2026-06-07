import numpy as np

DIR_UP = 1
DIR_DOWN = 2
FRONT_CONTAIN_BACK = 3
BACK_CONTAIN_FRONT = 4

def contain_relation(k1, k2):
    if k1["low"] < k2["low"] and k1["high"] < k2["high"]:
        return DIR_UP
    if k1["low"] > k2["low"] and k1["high"] > k2["high"]:
        return DIR_DOWN
    if k1["low"] <= k2["low"] and k1["high"] >= k2["high"]:
        return FRONT_CONTAIN_BACK
    if k1["low"] >= k2["low"] and k1["high"] <= k2["high"]:
        return BACK_CONTAIN_FRONT
    return -1

def merge_two(k1, k2, direction):
    merged = dict(k1)
    merged["end_idx"] = k2["end_idx"]
    merged["endtime"] = k2["endtime"]
    merged["volume"] = k1.get("volume", 0) + k2.get("volume", 0)
    merged["count"] = k1.get("count", 1) + k2.get("count", 1)
    merged["amount"] = k1.get("amount", 0) + k2.get("amount", 0)
    if direction == DIR_UP:
        merged["high"] = max(k1["high"], k2["high"])
        merged["low"] = max(k1["low"], k2["low"])
    else:
        merged["high"] = min(k1["high"], k2["high"])
        merged["low"] = min(k1["low"], k2["low"])
    merged["is_merge"] = 1
    return merged

def merge_klines(klines):
    if klines is None or len(klines) < 3:
        return []

    n = len(klines)

    merged = []
    direction = 0
    start_i = 0

    for i in range(n - 1):
        r = contain_relation(klines[i], klines[i + 1])
        if r == DIR_UP or r == DIR_DOWN:
            direction = r
            start_i = i
            break

    if direction == 0:
        return []

    cur = dict(klines[start_i])
    cur["start_idx"] = klines[start_i].get("index", start_i)
    cur["end_idx"] = klines[start_i].get("index", start_i)
    cur["is_merge"] = 0
    cur["count"] = 1
    cur["direction"] = direction

    for i in range(start_i + 1, n - 1):
        r = contain_relation(cur, klines[i])
        if r == DIR_UP or r == DIR_DOWN:
            merged.append(cur)

            direction = r
            cur = dict(klines[i])
            cur["start_idx"] = klines[i].get("index", i)
            cur["end_idx"] = klines[i].get("index", i)
            cur["is_merge"] = 0
            cur["count"] = 1
            cur["direction"] = direction
        else:
            cur = merge_two(cur, klines[i], direction)

    merged.append(cur)
    return merged

def build_kline_dict(row, idx):
    return {
        "index": idx,
        "date": row["date"],
        "open": row["open"],
        "high": row["high"],
        "low": row["low"],
        "close": row["close"],
        "volume": row.get("volume", 0),
        "amount": row.get("amount", 0),
        "starttime": row["date"],
        "endtime": row["date"],
        "start_idx": idx,
        "end_idx": idx,
        "count": 1,
        "direction": 0,
        "typing": 0,
        "is_merge": 0,
    }
