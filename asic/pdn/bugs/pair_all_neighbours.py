"""把每根线旁边所有的邻居都按最坏的反向动加起来。"""


def broken(rows: list[dict], tighter: float) -> list[tuple[str, str, float]]:
    extra: dict[str, list[tuple[float, str]]] = {}
    slack: dict[str, float] = {}
    for r in rows:
        slack[r["victim"]] = r["slack_ns"] - tighter
        extra.setdefault(r["victim"], []).append((r["couple_fF"] * r["ps_per_fF"] / 1000, r["neighbour"]))
    out = [(v, max(hits)[1], slack[v] - sum(x for x, _ in hits)) for v, hits in extra.items()]
    return sorted((t for t in out if slack[t[0]] >= 0 > t[2]), key=lambda t: t[2])
