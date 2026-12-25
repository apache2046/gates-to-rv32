#!/usr/bin/env python3
"""检查练习 lines：把程序带进 Linux，和 BusyBox 自己的 wc -l 比。"""
import re
import subprocess
import sys
from pathlib import Path

FILES = ["/etc/inittab", "/etc/hostname", "/bin/busybox", "/proc/meminfo"]          # 小文件、一行的、700 KB 的、/proc 里现做现给的
PIPE = "sh -c 'echo 1; sleep 1; echo 2' | /root/lines /proc/self/fd/0; echo rc=$?"      # 管道：隔一秒才来第二行，一次 read 只拿得到一行
CMDS = [c for f in FILES for c in (f"/root/lines {f}; echo rc=$?", f"wc -l < {f}")] + ["/root/lines /nothing; echo rc=$?", PIPE]
play = "< login:\n> root\n" + "".join(f"< ~ # \n> {c}\n" for c in CMDS) + "< ~ # \n> poweroff -f\n"
Path("build/lines.txt").write_text(play, encoding="utf-8")
p = subprocess.run(["build/lab", "--script", "build/lines.txt", "--max", "150M", "--load", "build/edit.dtb@0x80380040", "--load", "build/extra.cpio@0x80390000", "build/linux.elf"],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
text = p.stdout.decode("utf-8", "replace").replace("\r", "")
answer = {}                                       # 命令 → 它打印的几行，用空格连起来
for chunk in text.split("~ # ")[1:]:
    first, _, rest = chunk.partition("\n")
    answer[first.strip()] = " ".join(rest.split())
if any(c not in answer for c in CMDS):
    print("\n".join("      " + t for t in text.rstrip().split("\n")[-12:]))
    if "到了 --max" in text:
        print("FAIL  lines：太慢了，跑了这么多条指令还没有做完。/bin/busybox 有 70 万个字节，一次 read 只要一个字节，就要进内核 70 万次；一次多要一些")
    else:
        print("FAIL  lines：没有跑完全部命令。是不是哪一次把整个系统弄死了？没有 MMU，写错一个指针就可能写坏内核")
    sys.exit(1)
bad = 0
for f in FILES:
    got, want = answer[f"/root/lines {f}; echo rc=$?"], f"{answer[f'wc -l < {f}']} rc=0"
    bad += got != want
    print(f"{'ok  ' if got == want else 'FAIL'}  {f}：应当是 {want}，实际是 {got}")
got = answer["/root/lines /nothing; echo rc=$?"]
ok = re.search(r"rc=1$", got) is not None
bad += not ok
print(f"{'ok  ' if ok else 'FAIL'}  /nothing（没有这个文件）：最后应当是 rc=1，实际是 {got}")
got = answer[PIPE]
bad += got != "2 rc=0"
print(f"{'ok  ' if got == '2 rc=0' else 'FAIL'}  从管道里读，两行隔着一秒：应当是 2 rc=0，实际是 {got}")
if bad:
    print(f"FAIL  lines：{bad} 项不对")
    sys.exit(1)
print("PASS  lines")
