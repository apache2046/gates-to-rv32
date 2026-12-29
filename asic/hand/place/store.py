"""跑一遍要几个小时的结果攒在哪里：每一份单独一个文件，几个程序一起写也不会互相盖掉。

    build/results/<哪一类>/<名字>.json     这台机器上跑出来的
    data/<哪一类>.json                     随书带的一份（python3 store.py 把上面的合并进来），没有装版图工具的人用它看表
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "build" / "results"


def load(kind: str) -> dict[str, dict]:
    f = HERE / "data" / f"{kind}.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    for x in sorted((OUT / kind).glob("*.json")):
        d[x.stem] = json.loads(x.read_text(encoding="utf-8"))
    return d


def save(kind: str, name: str, r: dict) -> None:
    f = OUT / kind / f"{name}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.with_suffix(".new").write_text(json.dumps(r), encoding="utf-8")
    f.with_suffix(".new").replace(f)


def short(v):
    """随书带的一份，数字留四位有效就够了。"""
    return float(f"{v:.5g}") if isinstance(v, float) else {k: short(x) for k, x in v.items()} if isinstance(v, dict) else v


if __name__ == "__main__":
    for kind in sys.argv[1:] or sorted(d.name for d in OUT.iterdir()):
        d = {k: short(v) for k, v in load(kind).items()}
        (HERE / "data" / f"{kind}.json").write_text("{\n" + ",\n".join(f"{json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in d.items()) + "\n}\n", encoding="utf-8")
        print(f"data/{kind}.json：{len(d)} 份")
