// FemtoRV32-Quark 的转接头（练习 adapter 的参考答案）。
// 它发请求只举一个周期：mem_rstrb 是读，mem_wmask 不为 0 是写；地址和写数据会保持到这次访问完成。
// 之后它看 mem_rbusy / mem_wbusy：为 1 就等着，为 0 的那个周期就当作做完了，读数据也在那个周期里取走。
module dut (
    `include "ports.svh"
);
    logic [31:0] mem_addr, mem_wdata, mem_rdata;
    logic [3:0]  mem_wmask;
    logic        mem_rstrb, mem_rbusy, mem_wbusy;
    // 这一次是不是取指：端口上看不出来，看它的状态机（FETCH_INSTR 是第 0 位）
    logic        is_fetch;
    assign is_fetch = u_core.state[0] || u_core.state[1];

    // ── 请求：核只举一个周期，存储器没有马上收下，就替它记着、接着举 ──
    logic       start, unsent, pending, req, gnt, done;
    logic [3:0] mask_q;
    assign start = mem_rstrb || (mem_wmask != 4'b0000);
    assign req   = start || unsent;
    assign gnt   = is_fetch ? i_gnt : d_gnt;
    assign done  = i_rvalid || d_rvalid;
    always_ff @(posedge clk) begin
        if (rst) begin
            unsent  <= 1'b0;
            pending <= 1'b0;
        end else begin
            unsent <= req && !gnt;
            if (start)     pending <= 1'b1;
            else if (done) pending <= 1'b0;
        end
        if (start) mask_q <= mem_wmask;         // 下一个周期 mem_wmask 就变回 0 了，要自己记住
    end

    assign i_req   = req && is_fetch;
    assign i_addr  = mem_addr;
    assign d_req   = req && !is_fetch;
    assign d_addr  = mem_addr;
    assign d_be    = start ? mem_wmask : mask_q;
    assign d_we    = (d_be != 4'b0000);
    assign d_wdata = mem_wdata;

    // ── 应答：没有完成就让它等着 ──
    assign mem_rbusy = pending && !done;
    assign mem_wbusy = pending && !done;
    assign mem_rdata = i_rvalid ? i_rdata : d_rdata;

    /* verilator lint_off PINCONNECTEMPTY */
    FemtoRV32 #(.RESET_ADDR (32'd0), .ADDR_WIDTH (32)) u_core (
        .clk, .reset (!rst),                    // 名字叫 reset，却是低电平有效
        .mem_addr, .mem_wdata, .mem_wmask, .mem_rdata, .mem_rstrb, .mem_rbusy, .mem_wbusy);
    /* verilator lint_on PINCONNECTEMPTY */

`ifdef RETIRE
    // ── 退休口：它自己没有，从状态机里看 ──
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
