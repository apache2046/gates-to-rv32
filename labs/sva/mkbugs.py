"""由正确的设计生成 bugs/ 里“只改了一处”的版本：python3 -B mkbugs.py

设计改动之后重新运行一次，错误版本就跟着更新。要替换的那一段在原文里必须恰好出现一次。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FULL = "assign full  = (wr_addr == rd_addr) && (wr_ptr[AW] != rd_ptr[AW]);"
BUGS = [
    ("fifo.sv", "bugs/fifo_lap.sv", FULL, "assign full  = (wr_addr == rd_addr) && wr_ptr[AW] && !rd_ptr[AW];"),
    ("fifo.sv", "bugs/fifo_full32.sv", FULL, "assign full  = (wr_ptr == rd_ptr + DEPTH);"),
    ("fifo.sv", "bugs/fifo_push.sv", "assign push      = in_valid  && in_ready;     // 这个周期真的写进去了",
     "assign push      = in_valid;                  // 这个周期写进去了"),
    ("fifo.sv", "bugs/fifo_elseif.sv", "            if (pop)  rd_ptr <= rd_ptr + 1'b1;", "            else if (pop) rd_ptr <= rd_ptr + 1'b1;"),
    ("skid.sv", "bugs/skid_drop.sv", "assign out_valid = full || in_valid;", "assign out_valid = in_valid;"),
    ("skid.sv", "bugs/skid_reload.sv", "if (!full) kept <= in_data;", "kept <= in_data;"),
    ("arb_rr.sv", "bugs/arb_nolock.sv", "assign grant = locked ? grant_q : pick;", "assign grant = pick;"),
    ("recipes.sv", "bugs/recipes_off1.sv", "s1: assert property ($rose(req) |-> ##[1:4] ack)", "s1: assert property ($rose(req) |-> ##[1:3] ack)"),
]


def main() -> int:
    for src, dst, old, new in BUGS:
        text = (HERE / src).read_text(encoding="utf-8")
        if text.count(old) != 1:
            print(f"{src}：“{old.strip()}”出现了 {text.count(old)} 次，应当恰好一次")
            return 1
        (HERE / dst).write_text(text.replace(old, new), encoding="utf-8")
        print(f"  {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
