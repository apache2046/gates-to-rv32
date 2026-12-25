// 我们自己的多周期处理器 core_multi 的转接头。
// 它的 mem_valid / mem_ready 和 PicoRV32 是同一种握手：valid 拉高，地址不变，等到 ready。
module dut (
    `include "ports.svh"
);
    logic           mem_valid, mem_ready, sent, req, gnt, is_fetch;
    logic [31:0]    mem_addr, mem_wdata, mem_rdata;
    logic [3:0]     mem_wstrb;
    rv_pkg::retire_t ret;

    assign req       = mem_valid && !sent;
    assign mem_ready = i_rvalid || d_rvalid;
    assign mem_rdata = i_rvalid ? i_rdata : d_rdata;
`ifdef RETIRE
    assign is_fetch = (u_core.state == 3'd0);   // FETCH
`else
    assign is_fetch = 1'b0;                     // 综合的时候只有一个口
`endif
    assign i_req   = req && is_fetch;
    assign i_addr  = mem_addr;
    assign d_req   = req && !is_fetch;
    assign d_addr  = mem_addr;
    assign d_we    = (mem_wstrb != 4'b0000);
    assign d_be    = mem_wstrb;
    assign d_wdata = mem_wdata;
    assign gnt     = is_fetch ? i_gnt : d_gnt;

    always_ff @(posedge clk) begin
        if (rst)             sent <= 1'b0;
        else if (req && gnt) sent <= 1'b1;
        else if (mem_ready)  sent <= 1'b0;
    end

    /* verilator lint_off PINCONNECTEMPTY */
    core_multi #(.RESET_PC(32'd0)) u_core (
        .clk, .rst, .mem_valid, .mem_ready, .mem_addr, .mem_wdata, .mem_wstrb, .mem_rdata, .halt (), .illegal (), .ret);
    /* verilator lint_on PINCONNECTEMPTY */
`ifdef RETIRE
    assign ret_valid   = ret.valid;
    assign ret_pc      = ret.pc;
    assign ret_insn    = ret.insn;
    assign ret_rd      = ret.rd;
    assign ret_rd_data = ret.rd_data;
`endif
endmodule
