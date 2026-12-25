"""由正确的设计生成 bugs/ 里“只改了一处”的版本：python3 -B mkbugs.py

设计改动之后重新运行一次，错误版本就跟着更新。要替换的那一段在原文里必须恰好出现一次。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FULL = "assign full  = (wr_addr == rd_addr) && (wr_ptr[AW] != rd_ptr[AW]);"
BUGS = [
    ("fifo.sv", "fifo_lap", FULL, "assign full  = (wr_addr == rd_addr) && wr_ptr[AW] && !rd_ptr[AW];"),
    ("fifo.sv", "fifo_full32", FULL, "assign full  = (wr_ptr == rd_ptr + DEPTH);"),
    ("fifo.sv", "fifo_push", "assign push      = in_valid  && in_ready;     // 这个周期真的写进去了", "assign push      = in_valid;                  // 这个周期写进去了"),
    ("fifo.sv", "fifo_elseif", "            if (pop)  rd_ptr <= rd_ptr + 1'b1;", "            else if (pop) rd_ptr <= rd_ptr + 1'b1;"),
    ("seq101.sv", "seq101_back", "S101:    next = din ? S1 : S10;", "S101:    next = din ? S1 : IDLE;"),
    ("seq101.sv", "seq101_loose", "S10:     next = din ? S101 : IDLE;", "S10:     next = din ? S101 : S10;"),
    ("arb_rr.sv", "arb_fixed", "assign pick  = (later != '0) ? (later & (~later + 1'b1)) : (in_valid & (~in_valid + 1'b1));", "assign pick  = in_valid & (~in_valid + 1'b1);"),
    ("arb_rr.sv", "arb_sticky", "mask <= ~(grant | (grant - 1'b1));   // 比中选者高的那些位", "mask <= ~(grant - 1'b1);"),
    ("arb_rr.sv", "arb_extra", "mask <= ~(grant | (grant - 1'b1));   // 比中选者高的那些位", "mask <= (grant[0] && !mask[0]) ? '1 : ~(grant | (grant - 1'b1));"),
    ("skid2.sv", "skid2_lost", "main_v  <= spare_v || in_valid;", "main_v  <= in_valid;"),
    ("ram.sv", "ram_attr", "    logic [AW-1:0] a0;                      // 任选一个地址：没有初值，所以由求解器挑\n    always @(posedge clk) a0 <= a0;         // 挑定之后不再变\n",
     "    (* anyconst *) logic [AW-1:0] a0;\n"),
    ("skid2.sv", "skid2_swap", "main_d  <= spare_v ? spare_d : in_data;", "main_d  <= in_valid ? in_data : spare_d;"),
]


def main() -> int:
    for src, name, old, new in BUGS:
        text = (HERE / src).read_text(encoding="utf-8")
        if text.count(old) != 1:
            print(f"{src}：“{old.strip()}”出现了 {text.count(old)} 次，应当恰好一次")
            return 1
        (HERE / "bugs" / f"{name}.sv").write_text(text.replace(old, new), encoding="utf-8")
        print(f"  bugs/{name}.sv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
