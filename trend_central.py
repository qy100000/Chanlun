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

def build_expanded_centrals(centrals):
    """中枢扩展: 合并笔索引上重叠的相邻中枢, 构建高级别中枢
    返回 (expanded_groups, central_to_group_map)
    - expanded_groups: list of merged groups, each with high/low/start_idx/end_idx/member_indices
    - central_to_group_map: dict {central_index: group_index}
    """
    if not centrals or len(centrals) < 2:
        return centrals, {}

    sorted_c = sorted(centrals, key=lambda c: c["start_stroke_idx"])

    groups = []
    cur = {
        "high": sorted_c[0]["high"],
        "low": sorted_c[0]["low"],
        "start_stroke_idx": sorted_c[0]["start_stroke_idx"],
        "end_stroke_idx": sorted_c[0]["end_stroke_idx"],
        "member_indices": [sorted_c[0]["index"]],
    }

    for c in sorted_c[1:]:
        if c["start_stroke_idx"] <= cur["end_stroke_idx"]:
            cur["high"] = max(cur["high"], c["high"])
            cur["low"] = min(cur["low"], c["low"])
            cur["end_stroke_idx"] = max(cur["end_stroke_idx"], c["end_stroke_idx"])
            cur["member_indices"].append(c["index"])
        else:
            groups.append(cur)
            cur = {
                "high": c["high"],
                "low": c["low"],
                "start_stroke_idx": c["start_stroke_idx"],
                "end_stroke_idx": c["end_stroke_idx"],
                "member_indices": [c["index"]],
            }
    groups.append(cur)

    mapping = {}
    for gidx, g in enumerate(groups):
        for midx in g["member_indices"]:
            mapping[midx] = gidx

    return groups, mapping
