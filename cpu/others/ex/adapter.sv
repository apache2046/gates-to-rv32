// 练习 adapter：把 FemtoRV32-Quark 接到测试台上。
// 它的源代码在 .tools/cores/femtorv32/femtorv32_quark.v，去掉注释不到两百行。先读它的端口和最后的状态机，弄清楚：
//   · 它怎样表示“我要读”“我要写”？这个信号举几个周期？
//   · 它怎样知道读的数据到了？在哪个周期取走？
// 再照 adapters/ports.svh 里的规矩，把下面标着 TODO 的部分写完。别的地方不用改。
module dut (
    `include "ports.svh"
);
    logic [31:0] mem_addr, mem_wdata, mem_rdata;
    logic [3:0]  mem_wmask;
    logic        mem_rstrb, mem_rbusy, mem_wbusy;
    // 这一次是不是取指：端口上看不出来，看它的状态机（FETCH_INSTR 是第 0 位，WAIT_INSTR 是第 1 位）
    logic        is_fetch;
    assign is_fetch = u_core.state[0] || u_core.state[1];

    // ───────────── TODO：从这里开始 ─────────────
    // 请求：存储器可能不马上收（gnt 为 0），那就要替它把请求一直举着
    assign i_req   = 1'b0;
    assign i_addr  = 32'd0;
    assign d_req   = 1'b0;
    assign d_addr  = 32'd0;
    assign d_we    = 1'b0;
    assign d_be    = 4'b0000;
    assign d_wdata = 32'd0;
    // 应答：没有完成之前，让它等着
    assign mem_rbusy = 1'b1;
    assign mem_wbusy = 1'b1;
    assign mem_rdata = 32'd0;
    // ───────────── TODO：到这里结束 ─────────────

    /* verilator lint_off PINCONNECTEMPTY */
    FemtoRV32 #(.RESET_ADDR (32'd0), .ADDR_WIDTH (32)) u_core (
        .clk, .reset (!rst),                    // 名字叫 reset，却是低电平有效
        .mem_addr, .mem_wdata, .mem_wmask, .mem_rdata, .mem_rstrb, .mem_rbusy, .mem_wbusy);
    /* verilator lint_on PINCONNECTEMPTY */

`ifdef RETIRE
    // ── 退休口（写好了，不用改）：它自己没有，从状态机里看 ──
    // 状态 EXECUTE（第 2 位）里算出结果；要等的指令再进 WAIT_ALU_OR_MEM（第 3 位）。回到取指的那个周期，就是做完了一条
    logic        running;                       // 复位之后第一次进 WAIT_ALU_OR_MEM 时，手里还没有指令
    logic [31:0] pc_q;
    always_ff @(posedge clk) begin
        if (rst)                  running <= 1'b0;
        else if (u_core.state[2]) running <= 1'b1;
        if (u_core.state[2])      pc_q <= u_core.PC;
    end
    assign ret_valid   = (u_core.state[2] && !u_core.needToWait)
                      || (u_core.state[3] && running && !u_core.aluBusy && !mem_rbusy && !mem_wbusy);
    assign ret_pc      = u_core.state[2] ? u_core.PC : pc_q;
    assign ret_insn    = {u_core.instr, 2'b11};
    assign ret_rd      = u_core.writeBack ? u_core.rdId : 5'd0;
    assign ret_rd_data = u_core.writeBackData;
`endif
endmodule
