// PicoRV32 的转接头。它只有一个存储器口，取指和访存共用；复位是低电平有效。
// 它有两种接法，由 LOOKAHEAD 选：
//   0  看 mem_valid / mem_addr：它们出自触发器，处理器想好要访问之后的下一个周期才出现
//   1  看 mem_la_*（look-ahead）：同一次访问，早一个周期从组合逻辑直接给出来
// 接同步 RAM 时，差的这一个周期每次访问都要付。
module dut #(
    parameter bit LOOKAHEAD       = 1'b1,
    parameter bit BARREL_SHIFTER  = 1'b0,
    parameter bit REGS_DUALPORT   = 1'b1,
    parameter bit TWO_CYCLE_ALU   = 1'b0,
    parameter bit TWO_CYCLE_COMPARE = 1'b0,
    parameter bit TWO_STAGE_SHIFT = 1'b1,
    parameter bit MULDIV          = 1'b0,
    parameter bit CATCH           = 1'b1        // 发现不对齐的地址和非法指令就停机
) (
    `include "ports.svh"
);
    logic        mem_valid, mem_instr, mem_ready, la_read, la_write;
    logic [31:0] mem_addr, mem_wdata, la_addr, la_wdata, rdata;
    logic [3:0]  mem_wstrb, la_wstrb;

    logic sent;                                 // 这次访问已经交给存储器，在等应答
    logic early, req, gnt, is_fetch, write;
    assign early     = LOOKAHEAD && (la_read || la_write);
    assign req       = early || (mem_valid && !sent);
    assign write     = early ? la_write : (mem_wstrb != 4'b0000);
    assign mem_ready = i_rvalid || d_rvalid;
    assign rdata     = i_rvalid ? i_rdata : d_rdata;

    // 这次访问是不是取指。look-ahead 的那个周期端口上还看不出来，只好看它的内部信号；
    // 这个区分只是为了让测试台分开记账，综合的时候所有的请求都走访存口
`ifdef RETIRE
    assign is_fetch = early ? (u_core.mem_do_rinst || u_core.mem_do_prefetch) : mem_instr;
`else
    assign is_fetch = 1'b0;
`endif
    assign i_req   = req && is_fetch;
    assign i_addr  = early ? la_addr : mem_addr;
    assign d_req   = req && !is_fetch;
    assign d_addr  = i_addr;
    assign d_we    = write;
    assign d_be    = early ? la_wstrb : mem_wstrb;
    assign d_wdata = early ? la_wdata : mem_wdata;
    assign gnt     = is_fetch ? i_gnt : d_gnt;

    always_ff @(posedge clk) begin
        if (rst)             sent <= 1'b0;
        else if (req && gnt) sent <= 1'b1;
        else if (mem_ready)  sent <= 1'b0;
    end

    picorv32 #(
        .ENABLE_COUNTERS (1'b0), .ENABLE_COUNTERS64 (1'b0),
        .ENABLE_REGS_DUALPORT (REGS_DUALPORT), .BARREL_SHIFTER (BARREL_SHIFTER), .TWO_STAGE_SHIFT (TWO_STAGE_SHIFT),
        .TWO_CYCLE_ALU (TWO_CYCLE_ALU), .TWO_CYCLE_COMPARE (TWO_CYCLE_COMPARE),
        .CATCH_MISALIGN (CATCH), .CATCH_ILLINSN (CATCH),
        .ENABLE_FAST_MUL (MULDIV), .ENABLE_DIV (MULDIV)
    ) u_core (
        .clk, .resetn (!rst), .trap (),
        .mem_valid, .mem_instr, .mem_ready, .mem_addr, .mem_wdata, .mem_wstrb, .mem_rdata (rdata),
        .mem_la_read (la_read), .mem_la_write (la_write), .mem_la_addr (la_addr),
        .mem_la_wdata (la_wdata), .mem_la_wstrb (la_wstrb),
        .pcpi_valid (), .pcpi_insn (), .pcpi_rs1 (), .pcpi_rs2 (),
        .pcpi_wr (1'b0), .pcpi_rd (32'd0), .pcpi_wait (1'b0), .pcpi_ready (1'b0),
        .irq (32'd0), .eoi (), .trace_valid (), .trace_data ()
`ifdef RETIRE
        , .rvfi_valid (ret_valid), .rvfi_pc_rdata (ret_pc), .rvfi_insn (ret_insn),
        .rvfi_rd_addr (ret_rd), .rvfi_rd_wdata (ret_rd_data),
        .rvfi_order (), .rvfi_trap (), .rvfi_halt (), .rvfi_intr (), .rvfi_mode (), .rvfi_ixl (),
        .rvfi_rs1_addr (), .rvfi_rs2_addr (), .rvfi_rs1_rdata (), .rvfi_rs2_rdata (), .rvfi_pc_wdata (),
        .rvfi_mem_addr (), .rvfi_mem_rmask (), .rvfi_mem_wmask (), .rvfi_mem_rdata (), .rvfi_mem_wdata (),
        .rvfi_csr_mcycle_rmask (), .rvfi_csr_mcycle_wmask (), .rvfi_csr_mcycle_rdata (), .rvfi_csr_mcycle_wdata (),
        .rvfi_csr_minstret_rmask (), .rvfi_csr_minstret_wmask (), .rvfi_csr_minstret_rdata (), .rvfi_csr_minstret_wdata ()
`endif
    );
endmodule
