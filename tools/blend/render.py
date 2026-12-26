#!/usr/bin/env python3
"""渲染书里的三维图。需要装了 Blender（blender.org，开源，免费）；只想看书不需要它，渲染好的图已经在 src/scenes/out/ 里。

    python3 tools/blend/render.py mosfet                渲染 src/scenes/mosfet.py，结果放进 src/scenes/out/
    python3 tools/blend/render.py mosfet --draft        先看个大概：一半大小、采样少，放在 build/scenes/，几秒钟
    python3 tools/blend/render.py mosfet --only 3,4      分步骤的场景只渲染第 3、4 步（只用于 --draft）
    python3 tools/blend/render.py --stale                哪些图比场景文件旧；加 --all 就把它们全部重新渲染
    python3 tools/blend/render.py --list

每个场景的产物：<名字>.webp（分步骤的是 <名字>-1.webp、-2.webp …），<名字>.json（文字指着哪里），<名字>.m3d.js（网页里能转动的模型）。
Blender 只在后台运行，不会打开窗口。
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCENES, OUT, DRAFT = ROOT / "src/scenes", ROOT / "src/scenes/out", ROOT / "build/scenes"
HERE = Path(__file__).resolve().parent


def blender() -> str:
    for c in (os.environ.get("BLENDER", ""), shutil.which("blender") or "", "/Applications/Blender.app/Contents/MacOS/Blender"):
        if c and Path(c).exists():
            return c
    sys.exit("没有找到 Blender。从 https://www.blender.org/download/ 安装，或者用环境变量 BLENDER 指出它在哪里。")


def digest(name: str) -> str:
    """场景文件、它读的数据（文件里写 # data: 路径）和场景库一起算摘要：变了就要重新渲染。"""
    src = SCENES / f"{name}.py"
    h = hashlib.sha256(src.read_bytes())
    for f in ("kit.py", "crop.py"):
        h.update((HERE / f).read_bytes())
    for m in re.findall(r"^# data: (\S+)", src.read_text(encoding="utf-8"), re.M):
        p = ROOT / m
        h.update(p.read_bytes() if p.exists() else b"?")
    return h.hexdigest()[:16]


def names() -> list[str]:
    return sorted(p.stem for p in SCENES.glob("*.py") if not p.stem.startswith("_"))


def stale() -> list[str]:
    bad = []
    for n in names():
        j = OUT / f"{n}.json"
        if not j.exists() or json.loads(j.read_text(encoding="utf-8")).get("digest") != digest(n):
            bad.append(n)
    return bad


def render(name: str, draft: bool, only: list[int], mesh: bool) -> dict:
    out = DRAFT if draft else OUT
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with tempfile.TemporaryDirectory() as t:
        opt = {"out": f"{t}/{name}", "samples": 48 if draft else 320, "percent": 50 if draft else 100, "only": only, "mesh": mesh}
        p = subprocess.run([blender(), "--background", "--factory-startup", "--python-exit-code", "3", "--python", str(HERE / "boot.py"), "--", str(SCENES / f"{name}.py"), str(ROOT), json.dumps(opt)],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, errors="replace")
        text = p.stdout + p.stderr
        if p.returncode or "KIT done" not in text:
            keep = [x for x in text.split("\n") if x.strip() and "DeprecationWarning" not in x and "use_nodes" not in x]
            sys.exit(f"{name}：Blender 出错\n" + "\n".join(keep[-25:]))
        info = json.loads(Path(f"{t}/{name}.json").read_text(encoding="utf-8"))
        # 裁掉四周的空白、换成 WebP，都在 Blender 里做（它带着读写图片的库），这里只管调用
        crop = {"src": [f"{t}/{name}-{k}.png" for k in info["frames"]], "dst": [f"{t}/{name}-{k}.webp" for k in info["frames"]], "json": f"{t}/crop.json",
                "near": [bool(info["steps"]) and "near" in info["steps"][k - 1] for k in info["frames"]]}
        p = subprocess.run([blender(), "--background", "--factory-startup", "--python-exit-code", "3", "--python", str(HERE / "crop.py"), "--", json.dumps(crop)], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, errors="replace")
        if p.returncode or not Path(crop["json"]).exists():
            sys.exit(f"{name}：裁图出错\n{(p.stdout + p.stderr)[-1500:]}")
        box = json.loads(Path(crop["json"]).read_text(encoding="utf-8"))
        many = len(info["steps"]) > 1
        for old in out.glob(f"{name}*.webp"):
            if re.fullmatch(rf"{re.escape(name)}(-\d+)?\.webp", old.name) and not only:
                old.unlink()
        files = []
        for k in info["frames"]:
            f = out / (f"{name}-{k}.webp" if many else f"{name}.webp")
            shutil.copyfile(f"{t}/{name}-{k}.webp", f)
            files.append(f.name)

        def fix(p, uv="uv"):
            u0, v0, u1, v1 = box[uv]
            return [round((p[0] - u0) / (u1 - u0), 5), round((p[1] - v0) / (v1 - v0), 5)]

        def inside(p):                                  # 在凑近看的画面里看得见吗
            return box["obj"][0] <= p[0] <= box["obj"][2] and box["obj"][1] <= p[1] <= box["obj"][3]
        for q in info["labels"]:
            q["p"] = fix(q["p"])
            if "pn" in q:
                q["pn"] = {k: v for k, v in ((k, fix(p, "uvn")) for k, p in q["pn"].items()) if inside(v)}
        for q in info["dims"]:
            q["p"], q["q"] = fix(q["p"]), fix(q["q"])
            if "pn" in q:
                q["pn"] = {k: v for k, v in ((k, [fix(p, "uvn") for p in ps]) for k, ps in q["pn"].items()) if inside(v[0]) and inside(v[1])}
        for s in info["steps"]:
            if "frame" in s:
                s["frame"] = [*fix(s["frame"][:2]), *fix(s["frame"][2:])]
        for k in info["frames"]:                        # 没有文字的一步，读的人不知道该看哪里
            closer = bool(info["steps"]) and "near" in info["steps"][k - 1]
            if not any(q["steps"][0] <= k <= q["steps"][1] and (not closer or str(k) in q["pn"]) for q in info["labels"]):
                print(f"注意：{name} 第 {k} 步一处文字也没有")
        info.update(w=box["w"], h=box["h"], obj=[round(v, 5) for v in box["obj"]], files=files, digest="draft" if draft else digest(name))
        if mesh:
            raw = Path(f"{t}/{name}.bin").read_bytes()
            z = zlib.compressobj(9, zlib.DEFLATED, -15)
            data = z.compress(raw) + z.flush()
            head = {**info.pop("mesh"), "groups": info["groups"], "steps": [{k: v for k, v in s.items() if k != "frame"} for s in info["steps"]], "labels": [{"t": q["t"], "at": q["at"], "steps": q["steps"], "g": q["group"]} for q in info["labels"]]}
            js = f"(window.MODEL3D = window.MODEL3D || {{}})[{json.dumps(name)}] = {{head: {json.dumps(head, ensure_ascii=False, separators=(',', ':'))}, data: \"{base64.b64encode(data).decode()}\"}};\n"
            (out / f"{name}.m3d.js").write_text(js, encoding="utf-8")
            info["model"] = {"tris": head["tris"], "bytes": len(js)}
        for q in info["labels"]:
            q.pop("at")
        (out / f"{name}.json").write_text(json.dumps(info, ensure_ascii=False, indent=0), encoding="utf-8")
    kb = [round((out / f).stat().st_size / 1024) for f in files]
    print(f"{name:<18} {info['w']} x {info['h']}  {len(files)} 张 {kb} KB" + (f"  模型 {info['model']['tris']:,} 个三角形 {info['model']['bytes'] / 1024:.0f} KB" if mesh else "") + f"  {time.time() - t0:.0f} s  -> {out.relative_to(ROOT)}", flush=True)
    return info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--no-model", action="store_true", help="不导出能转动的模型")
    for f in ("list", "stale", "all"):
        ap.add_argument(f"--{f}", action="store_true")
    a = ap.parse_args()
    if a.list:
        print("\n".join(names()))
        return 0
    todo = a.names
    if a.stale:
        todo = stale()
        print("需要重新渲染：" + (" ".join(todo) or "没有"))
        if not a.all:
            return 0
    elif a.all:
        todo = names()
    for n in todo:
        if not (SCENES / f"{n}.py").exists():
            sys.exit(f"没有这个场景：src/scenes/{n}.py")
        render(n, a.draft, [int(x) for x in a.only.split(",") if x], not a.no_model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
