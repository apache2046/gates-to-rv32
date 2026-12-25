"""重新生成本目录里写错的文件（python3 -B kernel/bugs/make.py）。先别看：正文会一个一个讲，练习要你自己找。

文件名是“原文件__错在哪”，用的时候 make run-kstress BUG=switch__s11，它就顶替 kernel/switch.S。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUGS = [  # (原文件, 名字, [(原来的, 改成的)…])
    # 切换时忘了一个寄存器：不存，也不取
    ("switch.S", "s11", [("        sw      s11, 48(sp)\n", ""), ("        lw      s11, 48(sp)\n", "")]),
    # trap 入口忘了一个寄存器
    ("entry.S", "t5", [("        sw      t5, 56(sp)\n", ""), ("        lw      t5, 56(sp)\n", "")]),
    # 忘了 mepc：换过人以后，回到的是别人被打断的地方
    ("preempt_entry.S", "mepc", [("        csrw    mepc, t0\n", "")]),
    ("entry.S", "mepc", [("        csrw    mepc, t0\n", "")]),
    # 忘了 mstatus：MPP 是上一次 mret 留下的 00，这个任务回来时就到了 U 态
    ("entry.S", "mstatus", [("        csrw    mstatus, t1             # 这时中断还关着：存的时候 MIE 已经是 0，等 mret 才打开\n", "")]),
    # 过早开中断：寄存器还没有取完
    ("entry.S", "early", [("2:      lw      ra,  0(sp)\n", "2:      csrsi   mstatus, 8              # 早点打开中断，响应快一些\n        lw      ra,  0(sp)\n")]),
    # 丢失的唤醒：先看，后关中断
    ("sync.c", "lost", [("""void sem_take(sem_t *s)
{
    const uint32_t st = irq_off();
    if (s->count > 0)
        s->count--;
    else
        wait_in(&s->waiters);                   // sem_give 会直接交一个到手里，醒来不用再看 count
    leave(st);
}""", """void sem_take(sem_t *s)
{
    if (*(volatile int *)&s->count > 0) {
        const uint32_t st = irq_off();
        s->count--;
        leave(st);
    } else {
        const uint32_t st = irq_off();
        wait_in(&s->waiters);                   // sem_give 会直接交一个到手里，醒来不用再看 count
        leave(st);
    }
}""")]),

    # 放锁时忘了把借来的优先级还回去
    ("sync.c", "keep", [("    if (current->prio != prio)\n        set_prio(current, prio);\n", "    (void)prio;\n")]),
    # 队列的操作没有关中断
    ("kernel.c", "nolock", [("    const uint32_t s = irq_off();\n    wake(current);                              // 拿出来", "    const uint32_t s = 8;\n    wake(current);                              // 拿出来")]),
]


def main() -> int:
    for src, name, edits in BUGS:
        text = (HERE.parent / src).read_text(encoding="utf-8")
        for old, new in edits:
            if text.count(old) != 1:
                print(f"{src} {name}：要替换的文字出现了 {text.count(old)} 次：{old[:70]!r}")
                return 1
            text = text.replace(old, new)
        stem, dot, suffix = src.rpartition(".")
        (HERE / f"{stem}__{name}.{suffix}").write_text(text, encoding="utf-8")
    print(f"写好了 {len(BUGS)} 份")
    return 0


if __name__ == "__main__":
    sys.exit(main())
