"""tinychip 一章的生成器：音乐盒的参考设计在仿真里发出的声音，给部件 tunebox 用。数据全部来自测试时录下的引脚变化。"""
from genlib import GenError, data_block, gen, run

LAB = "asic/tiny"
STEP = 2560                                       # 灯的亮度每 10 个 PWM 周期取一个平均值


@gen("tinychip_tune")
def tune(pg, pos, kw, cap):
    f = "../gds/build/music/frames/tune.txt"
    res = run("make test P=sol/music", LAB, save=[f])
    if "PASS" not in res.out:
        raise GenError("音乐盒的参考设计没有通过测试：" + res.out[-300:])
    rows = [tuple(map(int, x.split())) for x in res.files[f].read_text().splitlines()]
    end, last, runs = rows[-1][0], 0, []
    if rows[0][1] != 0:
        raise GenError("声音脚应当从 0 开始")
    for (t, a, _), (_, p, _) in zip(rows[1:], rows):
        if a != p:
            if runs and runs[-1][0] == t - last:
                runs[-1][1] += 1
            else:
                runs.append([t - last, 1])
            last = t
    lit = [0.0] * (end // STEP + 1)
    for (t0, _, b), (t1, _, _) in zip(rows, rows[1:]):
        while b and t0 < t1:                      # 把亮着的一段分给它经过的每一小段
            e = min(t1, (t0 // STEP + 1) * STEP)
            lit[t0 // STEP] += e - t0
            t0 = e
    led = [round(100 * x / STEP, 1) for x in lit[:-1]]
    if not (min(led) < 3 and max(led) > 97):
        raise GenError(f"灯的亮度不对：{min(led)} – {max(led)}")
    return data_block("tunebox-data", {"hz": 100000, "end": end, "step": STEP, "a": runs, "led": led})
