"""“项目：做一台游戏机”的生成器：真的运行里截下来的几帧。"""
import shutil
from pathlib import Path

import markup
from genlib import gen, run

ROOT = Path(__file__).resolve().parents[2]


@gen("game_frames")
def game_frames(pg, pos, kw, cap):
    """pos：每张是 帧号:说明（空格写成下划线）。参考答案在芯片上跑录好的按键，显示器收到的那几帧。"""
    want = [(int(p.split(":", 1)[0]), p.split(":", 1)[1].replace("_", " ")) for p in pos]
    files = [f"build/snake-{n:04d}.png" for n, _ in want]
    res = run(f"make -s snake-shots SOL=1 SHOTS={','.join(str(n) for n, _ in want)}", "soc", save=files)
    out = ROOT / "book/img"
    out.mkdir(parents=True, exist_ok=True)
    cells = []
    for (n, text), f in zip(want, files):
        name = f"game-{n:04d}.png"
        if not (out / name).exists() or (out / name).read_bytes() != res.files[f].read_bytes():
            shutil.copyfile(res.files[f], out / name)
        pg.stats["img"] += 1
        cells.append(f'<span style="display:block;width:258px"><img src="img/{name}" alt="第 {n} 帧：{text}" loading="lazy" style="width:258px;display:block"><small>第 {n} 帧　{text}</small></span>')
    art = f'<div style="display:flex;gap:12px;flex-wrap:wrap;justify-content:center;text-align:center">{"".join(cells)}</div>'
    return markup.figure(pg, art, cap, cls="pic", ident="game_frames", src="显示器收到的画面，make snake-shots SOL=1", zoom=False)
