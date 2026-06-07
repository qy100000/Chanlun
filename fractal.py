NO_TYPING = 0
TOP_TYPING = 1
BOTTOM_TYPING = 2

def judge_typing(merged, idx):
    left = merged[idx - 1]
    self_k = merged[idx]
    right = merged[idx + 1]

    if (self_k["high"] > left["high"] and self_k["low"] > left["low"] and
            self_k["high"] > right["high"] and self_k["low"] > right["low"]):
        return TOP_TYPING
    if (self_k["high"] < left["high"] and self_k["low"] < left["low"] and
            self_k["high"] < right["high"] and self_k["low"] < right["low"]):
        return BOTTOM_TYPING
    return NO_TYPING

def find_typing_high_low(merged, idx):
    high = max(k["high"] for k in merged[idx - 1: idx + 2])
    low = min(k["low"] for k in merged[idx - 1: idx + 2])
    return high, low

def mark_typings(merged):
    if merged is None or len(merged) < 3:
        return

    for k in merged:
        k["typing"] = NO_TYPING

    n = len(merged)
    typings = []

    for i in range(1, n - 1):
        t = judge_typing(merged, i)
        if t != NO_TYPING:
            typings.append((i, t))

    if len(typings) < 2:
        return

    filtered = []
    last_idx, last_type = typings[0]
    filtered.append((last_idx, last_type))

    for idx, t in typings[1:]:
        if t == last_type:
            if t == TOP_TYPING:
                if merged[idx]["high"] > merged[last_idx]["high"]:
                    filtered[-1] = (idx, t)
                    last_idx = idx
            else:
                if merged[idx]["low"] < merged[last_idx]["low"]:
                    filtered[-1] = (idx, t)
                    last_idx = idx
        else:
            gap = idx - last_idx
            if gap >= 4:
                if last_type == TOP_TYPING:
                    last_high, last_low = find_typing_high_low(merged, last_idx)
                    this_high, this_low = find_typing_high_low(merged, idx)
                    if t == TOP_TYPING and this_high > last_high:
                        filtered.append((idx, t))
                        last_idx, last_type = idx, t
                    elif t == BOTTOM_TYPING:
                        if this_low < last_low:
                            filtered.append((idx, t))
                            last_idx, last_type = idx, t
                        elif gap >= 21:
                            filtered.append((idx, t))
                            last_idx, last_type = idx, t
                elif gap >= 21:
                    filtered.append((idx, t))
                    last_idx, last_type = idx, t

    for idx, t in filtered:
        merged[idx]["typing"] = t
