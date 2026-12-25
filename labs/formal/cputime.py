"""运行一条命令，量它和它的全部子孙进程一共用了多少处理器时间。

机器上还有别的程序在跑时，墙上时钟不可信；而 yosys-smtbmc 收工时直接把求解器杀掉，系统的 getrusage 看不到求解器用掉的时间。
所以这里每隔一小会儿看一眼进程表，记住每个子孙进程最后一次被看到时的累计时间，最后相加。误差是一个间隔。
"""
from __future__ import annotations

import re
import subprocess
import threading
import time


def seconds(t: str) -> float:
    """ps 的时间写法：[[天-]时:]分:秒"""
    d, _, rest = t.rpartition("-")
    s = 0.0
    for part in rest.split(":"):
        s = s * 60 + float(part)
    return s + (86400 * int(d) if d else 0)


def run(cmd: list[str], cwd, limit: float | None = None, every: float = 0.1) -> tuple[int | None, str, float]:
    """返回（退出码，输出，处理器秒数）。超过 limit 处理器秒就杀掉，退出码为 None"""
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out: list[str] = []
    reader = threading.Thread(target=lambda: out.append(p.stdout.read()))
    reader.start()
    used: dict[int, float] = {}
    killed = False
    while p.poll() is None:
        rows = [m.groups() for m in re.finditer(r"^\s*(\d+)\s+(\d+)\s+(\S+)", subprocess.run(["ps", "-Ao", "pid,ppid,time"], stdout=subprocess.PIPE, text=True).stdout, re.M)]
        kids: dict[int, list[int]] = {}
        cpu = {}
        for pid, ppid, t in rows:
            kids.setdefault(int(ppid), []).append(int(pid))
            cpu[int(pid)] = t
        todo = [p.pid]
        seen = set()
        while todo:
            x = todo.pop()
            if x in cpu and x not in seen:
                seen.add(x)
                used[x] = max(used.get(x, 0.0), seconds(cpu[x]))
                todo += kids.get(x, [])
        if limit and sum(used.values()) > limit:
            killed = True
            for x in seen:
                subprocess.run(["kill", "-9", str(x)], stderr=subprocess.DEVNULL)
            break
        time.sleep(every)
    p.wait()
    reader.join(5)
    return None if killed else p.returncode, "".join(out), round(sum(used.values()), 2)
