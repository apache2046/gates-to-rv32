"""从 core_pipe.sv 生成几份“换一种做法”的流水线（python3 -B alt/make.py）。和原文件只差下面列出的几处。

  core_pipe__brid.sv   分支和跳转提前到 ID 段判定：成立时只作废 1 条，代价是 ID 段多了比较器，前面的结果还要更早送到
用法和 bugs/ 里的一样：make cosim-all DUT=alt/core_pipe__brid.sv
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEXT = (HERE / "../core_pipe.sv").resolve().read_text(encoding="utf-8")


def variant(name: str, head: str, edits: list[tuple[str, str]]) -> None:
    text = TEXT
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"{name}：要替换的文字出现了 {text.count(old)} 次（应为 1 次）：{old[:70]}")
        text = text.replace(old, new)
    out = HERE / f"core_pipe__{name}.sv"
    out.write_text(head + text, encoding="utf-8")
    print(f"alt/{out.name}")


variant("brid", "// 由 alt/make.py 从 core_pipe.sv 生成：分支和跳转改在 ID 段判定，其余完全相同。\n", [
    # 级间寄存器：只有退休记录需要把“下一条去哪里”带到 EX
    ("        logic [31:0]     insn;        // 只给退休记录用，综合时会被删掉\n    } id_ex_t;",
     "        logic [31:0]     insn;        // 只给退休记录用，综合时会被删掉\n        logic [31:0]     next_pc;     // 同上：在 ID 段就知道下一条去哪里了\n    } id_ex_t;"),
    ("    logic        kill;                // 作废 IF、ID 两段里的指令\n    logic        redirect;            // EX 段决定改变 PC",
     "    logic [1:0]  kill;                // 作废：kill[1] 是 IF 段的那条，kill[0] 是 ID 段的那条\n    logic        redirect;            // ID 段决定改变 PC"),
    ("        if (rst || kill) begin\n            if_id <= '0;", "        if (rst || kill[1]) begin\n            if_id <= '0;"),
    ("        if (rst || kill || stall || !if_id.valid) begin", "        if (rst || kill[0] || stall || !if_id.valid) begin"),
    ("            id_ex.insn     <= if_id.insn;\n",
     "            id_ex.insn     <= if_id.insn;\n            id_ex.next_pc  <= redirect ? target : if_id.pc + 32'd4;\n"),
    # ID 段多出来的电路：操作数的 forwarding、比较器、目标地址的加法器
    ("    // 注意写口：接的是 WB 段",
     """    // ── 分支在这里就要判定，所以操作数也要在这里就拿到新值 ──
    // 前 1 条的结果还在 EX 里算：来不及，只能 stall。前 2 条的在 EX/MEM 里：forwarding。
    // 前 3 条的正在写寄存器堆：先写后读
    logic [31:0] br_a, br_b, br_target;
    logic        br_eq, br_lt, br_ltu, br_cond, ex_stop;
    logic        br_new;                   // EX/MEM 里有没有刚算好的结果
    assign br_new = FORWARD && ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0;
    assign br_a   = (br_new && ex_mem.rd == id_rs1) ? ex_mem.result : id_rs1_data;
    assign br_b   = (br_new && ex_mem.rd == id_rs2) ? ex_mem.result : id_rs2_data;
    assign br_eq  = (br_a == br_b);
    assign br_lt  = ($signed(br_a) < $signed(br_b));
    assign br_ltu = (br_a < br_b);
    always_comb begin
        case (if_id.insn[14:12])
            3'b000:  br_cond = br_eq;          // beq
            3'b001:  br_cond = !br_eq;         // bne
            3'b100:  br_cond = br_lt;          // blt
            3'b101:  br_cond = !br_lt;         // bge
            3'b110:  br_cond = br_ltu;         // bltu
            default: br_cond = !br_ltu;        // bgeu
        endcase
    end
    // ALU 在下一段，目标地址要另用一个加法器
    assign br_target = (id_ctrl.jalr ? br_a : if_id.pc) + id_imm;
    assign target    = {br_target[31:1], br_target[0] && !id_ctrl.jalr};
    assign redirect  = if_id.valid && !stall && !ex_stop
                       && (id_ctrl.jump || (id_ctrl.branch && br_cond));

    // 注意写口：接的是 WB 段"""),
    # EX 段：比较器和改向搬走了
    ("""    // 分支比较器：ALU 正忙着算跳转目标，比较另用一组电路
    logic eq, lt, ltu, cond, ex_stop;
    assign eq  = (ex_rs1_data == ex_rs2_data);
    assign lt  = ($signed(ex_rs1_data) < $signed(ex_rs2_data));
    assign ltu = (ex_rs1_data < ex_rs2_data);

    always_comb begin
        case (id_ex.funct3)
            3'b000:  cond = eq;          // beq
            3'b001:  cond = !eq;         // bne
            3'b100:  cond = lt;          // blt
            3'b101:  cond = !lt;         // bge
            3'b110:  cond = ltu;         // bltu
            default: cond = !ltu;        // bgeu
        endcase
    end

    // 分支和跳转到 EX 才见分晓：这时后面已经跟进来两条指令了
    assign redirect = id_ex.valid && (id_ex.ctrl.jump || (id_ex.ctrl.branch && cond));
    assign target   = {alu_y[31:1], alu_y[0] && !id_ex.ctrl.jalr};
    assign ex_stop  =""",
     """    assign ex_stop  ="""),
    ("            ex_mem.ret.next_pc  <= ex_stop ? id_ex.pc : redirect ? target : ex_pc4;", "            ex_mem.ret.next_pc  <= ex_stop ? id_ex.pc : id_ex.next_pc;"),
    # stall：分支、jalr 要等的情形多了两种
    ("    assign stall    = STALL && if_id.valid && load_use;",
     """    // 分支和 jalr 在 ID 段就要用操作数：前 1 条不管是什么，结果都还没出来；
    // 前 2 条如果是取数，数据也还在路上
    logic early, wait_ex, wait_mem;
    assign early    = id_ctrl.branch || id_ctrl.jalr;
    assign wait_ex  = id_ex.valid && id_ex.ctrl.reg_we && id_ex.rd != 5'd0
                      && ((id_ctrl.uses_rs1 && id_rs1 == id_ex.rd) ||
                          (id_ctrl.uses_rs2 && id_rs2 == id_ex.rd));
    assign wait_mem = ex_mem.valid && ex_mem.ctrl.mem_re && ex_mem.rd != 5'd0
                      && ((id_ctrl.uses_rs1 && id_rs1 == ex_mem.rd) ||
                          (id_ctrl.uses_rs2 && id_rs2 == ex_mem.rd));
    assign stall    = STALL && if_id.valid && (load_use || (early && (wait_ex || wait_mem)));"""),
    ("""    // flush：EX 段改了 PC，IF、ID 两段里的是顺着错误方向取进来的指令。
    // 遇到 ebreak 也一样：它后面的不该执行
    assign kill     = (FLUSH && redirect) || ex_stop;""",
     """    // flush：分支自己还在 ID，它后面只跟进来一条（在 IF）。
    // ebreak 仍然在 EX 段处理，后面是两条
    assign kill     = {(FLUSH && redirect) || ex_stop, ex_stop};"""),
])
