"""练习 pair 的参考答案。"""


def broken(rows: list[dict], tighter: float) -> list[tuple[str, str, float]]:
    # 受害的线 → [(多出来的纳秒, 邻居)]
    extra: dict[str, list[tuple[float, str]]] = {}
    slack: dict[str, float] = {}
    for r in rows:
        v = r["victim"]
        slack[v] = r["slack_ns"] - tighter
        meet = (r["victim_from_ns"] <= r["neighbour_to_ns"]
                and r["neighbour_from_ns"] <= r["victim_to_ns"])
        if meet:
            more = r["couple_fF"] * r["ps_per_fF"] / 1000
            extra.setdefault(v, []).append((more, r["neighbour"]))
    out = []
    for v, hits in extra.items():
        left = slack[v] - sum(more for more, _ in hits)
        if slack[v] >= 0 > left:
            out.append((v, max(hits)[1], left))
    return sorted(out, key=lambda t: t[2])
