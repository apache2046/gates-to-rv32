"""由 core_multi.sv 生成几份改动过的处理器（core_multi.sv 改了以后重新运行：python3 -B alt/make.py）。

  prefetch/core_multi.sv        运算指令走到 EXEC 时，顺手把下一条指令取回来
  prefetch_stale/core_multi.sv  同上，但忘了处理“刚写就读”，是错的
  both/core_multi.sv            预取，再加上 EXEC 和 MEM 合并
  serial/core_serial.sv         练习 serial 用的处理器：ALU 每个周期只算一位，所以处理器也要等 ALU
  ../sol/merge/core_multi.sv    练习 merge 的参考答案：EXEC 算出地址，当个周期就去访存，省掉 MEM
  ../ex/merge/core_multi.sv     练习 merge 的骨架：就是原来的处理器
  ../ex/fixwait/core_multi.sv   练习 fixwait：藏着两处只有存储器慢的时候才出错的地方
  ../sol/fixwait/core_multi.sv  改好以后，就是原来的处理器
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = (HERE.parent / "core_multi.sv").read_text(encoding="utf-8")
HEAD = BASE.split("\n", 1)[0]


def edit(text: str, pairs: list[tuple[str, str]]) -> str:
    for a, b in pairs:
        if text.count(a) != 1:
            sys.exit(f"出现 {text.count(a)} 次（应为 1 次）：{a[:90]}")
        text = text.replace(a, b)
    return text


def merge(text: str) -> str:
    return edit(text, [
        ("    typedef enum logic [2:0] {FETCH, DECODE, EXEC, MEM, BRANCH} state_t;\n", "    typedef enum logic [1:0] {FETCH, DECODE, EXEC, BRANCH} state_t;\n"),
        ("    logic [31:0] a;                    // 第一个操作数；取数和存数走到 EXEC 之后，换成地址\n",
         "    logic [31:0] a;                    // 第一个操作数，访存期间不变，所以地址也不变\n"),
        ("""                     (state == EXEC)   ? ctrl.reg_we && !pc_in_exec && !is_mem :
                     (state == MEM)    ? ctrl.reg_we && mem_ready : 1'b0;
""", """                     (state == EXEC)   ? ctrl.reg_we && !pc_in_exec && (!is_mem || mem_ready) : 1'b0;
"""),
        ("        if (state == EXEC)   a    <= alu_y;\n", ""),
        ("                if (is_mem)           state_next = MEM;\n                else if (ctrl.branch) state_next = BRANCH;\n                else                  state_next = FETCH;\n"
         "            MEM:\n                if (mem_ready) state_next = FETCH;\n",
         "                if (is_mem && !mem_ready) state_next = EXEC;         // 存储器还没好，留在这一步等\n"
         "                else if (ctrl.branch)     state_next = BRANCH;\n                else                      state_next = FETCH;\n"),
        ("    assign mem_valid = (state == FETCH || state == MEM) && !rst;\n    assign mem_addr  = (state == MEM) ? {a[31:2], 2'b00} : pc;\n"
         "    lsu u_lsu (.offset (a[1:0]), .funct3, .we (ctrl.mem_we && state == MEM), .store_data (rs),\n",
         "    logic access;                                            // EXEC 里正在访存，地址直接取自 ALU\n    assign access    = (state == EXEC) && is_mem;\n"
         "    assign mem_valid = (state == FETCH || access) && !rst;\n    assign mem_addr  = access ? {alu_y[31:2], 2'b00} : pc;\n"
         "    lsu u_lsu (.offset (alu_y[1:0]), .funct3, .we (ctrl.mem_we && access), .store_data (rs),\n"),
        ("                       (state == EXEC)   ? state_next == FETCH :\n                       (state == MEM)    ? mem_ready : (state == BRANCH);\n",
         "                       (state == EXEC)   ? state_next == FETCH : (state == BRANCH);\n"),
        ("    assign ret.mem_addr  = is_mem ? a : 32'd0;\n", "    assign ret.mem_addr  = is_mem ? alu_y : 32'd0;\n"),
        ("(mem_rdata >> {a[1:0], 3'b000})", "(mem_rdata >> {alu_y[1:0], 3'b000})"),
    ])


def prefetch(text: str, bypass: str = "1'b1") -> str:
    merged = "access" in text
    return edit(text, [
        ("    assign pc_in_exec = ctrl.jump || is_auipc;              // 这三条先写 rd，下一步再改 pc\n",
         "    assign pc_in_exec = ctrl.jump || is_auipc;              // 这三条先写 rd，下一步再改 pc\n\n"
         "    // 运算指令走到 EXEC 时存储器端口空着，pc 也已经指着下一条：顺手去取，取到了就跳过 FETCH\n"
         "    logic prefetch;\n    assign prefetch = (state == EXEC) && !is_mem && !ctrl.branch && !pc_in_exec;\n"),
        ("    // ───────────────── 寄存器堆：取指完成的那个沿读 rs1，其余的沿读 rs2 ─────────────────\n",
         "    // ───────────────── 寄存器堆：取指完成的那个沿读 rs1，其余的沿读 rs2 ─────────────────\n"
         + ("    // 预取时，这个沿既写上一条的 rd，又读下一条的 rs1。两个可能是同一个寄存器，所以要打开旁路\n" if bypass == "1'b1" else "")),
        ("    assign raddr = (state == FETCH) ? mem_rdata[19:15] : ir[24:20];\n    regfile_1r u_regs (.clk,",
         "    assign raddr = (state == FETCH || prefetch) ? mem_rdata[19:15] : ir[24:20];\n    regfile_1r #(.BYPASS (" + bypass + ")) u_regs (.clk,"),
        ("    assign fetched = (state == FETCH) && mem_ready;\n", "    assign fetched = (state == FETCH || prefetch) && mem_ready;\n"),
        (("                else if (ctrl.branch)     state_next = BRANCH;\n                else                      state_next = FETCH;\n" if merged else
          "                else if (ctrl.branch) state_next = BRANCH;\n                else                  state_next = FETCH;\n"),
         "                else if (ctrl.branch) state_next = BRANCH;\n                else if (fetched)     state_next = DECODE;           // 下一条已经取到了\n"
         "                else                  state_next = FETCH;\n"),
        (("(state == FETCH || access) && !rst;" if merged else "(state == FETCH || state == MEM) && !rst;"),
         ("(state == FETCH || access || prefetch) && !rst;" if merged else "(state == FETCH || state == MEM || prefetch) && !rst;")),
        ("(state == EXEC)   ? state_next == FETCH :", "(state == EXEC)   ? !ctrl.branch && " + ("(!is_mem || mem_ready) :" if merged else "!is_mem :")),
    ])


def serial(text: str) -> str:
    return edit(text, [
        ("module core_multi #(", "module core_serial #("),
        ("    assign pc_in_exec = ctrl.jump || is_auipc;              // 这三条先写 rd，下一步再改 pc\n",
         "    assign pc_in_exec = ctrl.jump || is_auipc;              // 这三条先写 rd，下一步再改 pc\n\n"
         "    // 串行 ALU 一次要算 32 个周期，所以和存储器一样握手：alu_valid 拉高，操作数保持不变，等到 alu_ready\n"
         "    logic alu_valid, alu_ready, step;\n"
         "    assign alu_valid = !rst && ((state == EXEC) || (state == BRANCH) ||\n"
         "                                (state == DECODE && !(ctrl.branch || ctrl.halt || ctrl.illegal)));\n"
         "    assign step      = !alu_valid || alu_ready;             // 这一步的事做完了，可以往下走\n"),
        ("取指完成的那个沿读 rs1，其余的沿读 rs2", "离开 DECODE 之前读 rs1，之后读 rs2"),
        ("    assign raddr = (state == FETCH) ? mem_rdata[19:15] : ir[24:20];\n",
         "    assign raddr = (state == FETCH)           ? mem_rdata[19:15] :\n"
         "                   (state == DECODE && !step) ? ir[19:15] : ir[24:20];\n"),
        ("    alu u_alu (.a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(alu_op)), .y (alu_y));\n",
         "    alu_serial u_alu (.clk, .rst, .valid (alu_valid), .ready (alu_ready),\n"
         "                      .a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(alu_op)), .y (alu_y));\n"),
        ("    assign pc_we   = (state == DECODE) ?", "    assign pc_we   = !step ? 1'b0 :\n                     (state == DECODE) ?"),
        ("    assign rd_we   = (state == DECODE) ?", "    assign rd_we   = !step ? 1'b0 :\n                     (state == DECODE) ?"),
        ("        if (state == EXEC)   a    <= alu_y;\n", "        if (state == EXEC && step) a <= alu_y;            // 算完之前 a 是操作数，不能动\n"),
        ("        state_next = state;\n        case (state)\n", "        state_next = state;\n        if (step) case (state)\n"),
        ("(state == MEM)    ? mem_ready : (state == BRANCH);\n    assign size", "(state == MEM)    ? mem_ready : (state == BRANCH) && step;\n    assign size"),
    ])


def fixwait(text: str) -> str:
    return edit(text, [
        ("        if (state == EXEC)   a    <= alu_y;\n", "        if (state != DECODE) a    <= alu_y;\n"),
        ("            MEM:\n                if (mem_ready) state_next = FETCH;\n", "            MEM:\n                if (mem_ready || ctrl.mem_we) state_next = FETCH;    // 存数没有结果要等\n"),
        ("(state == MEM)    ? mem_ready : (state == BRANCH);\n    assign size", "(state == MEM)    ? state_next == FETCH : (state == BRANCH);\n    assign size"),
    ])


def put(rel: str, text: str, head: str) -> None:
    p = (HERE / rel).resolve()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.replace(HEAD, head, 1), encoding="utf-8")
    print(p.relative_to(HERE.parent))


put("prefetch/core_multi.sv", prefetch(BASE), "// 多周期 RV32I 处理器，带预取：运算指令执行的同时，把下一条指令取回来")
put("prefetch_stale/core_multi.sv", prefetch(BASE, "1'b0"), "// 多周期 RV32I 处理器，带预取")
put("both/core_multi.sv", prefetch(merge(BASE)), "// 多周期 RV32I 处理器，EXEC 和 MEM 合并，并且带预取")
put("serial/core_serial.sv", serial(BASE), "// 多周期 RV32I 处理器，配一个每周期只算一位的 ALU：凡是用到 ALU 的步骤都要等它")
put("../ex/merge/core_multi.sv", BASE, "// 练习：把 EXEC 和 MEM 合并成一步，取数和存数各省一个周期。\n// 这一份就是正文里的处理器，每一处要改的地方自己找")
put("../sol/merge/core_multi.sv", merge(BASE), "// 多周期 RV32I 处理器，EXEC 和 MEM 合并：ALU 算出地址，当个周期就送给存储器")
put("../ex/fixwait/core_multi.sv", fixwait(BASE), "// 练习：这一份在应答快的存储器上全对，存储器一慢就出错。错了两处，找出来，改好")
put("../sol/fixwait/core_multi.sv", BASE, "// 练习 fixwait 的参考答案：和 core_multi.sv 相同")
