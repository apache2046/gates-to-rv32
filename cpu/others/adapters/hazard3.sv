// Hazard3 的转接头。两个口都是 AHB-Lite，和别人有两处不同：
//   · 一次访问分两拍：地址拍给地址，下一拍（数据拍）才给写数据、收读数据。所以写数据比地址晚一个周期；
//   · 没有单独的 gnt：hready 为 1，既表示上一次的数据拍完成，也表示这个周期的地址已经收下。
// 复位是低电平有效，而且是异步的。
module dut #(
    parameter bit MULDIV    = 1'b0,
    parameter bit FAST      = 1'b0,             // 1：把花面积换速度的选项都打开
    parameter bit TRAPS     = 1'b0,             // 要不要 CSR 和 trap
    parameter bit BTB       = 1'b0,             // 只有一项的分支预测
    parameter bit REDUCED_BYPASS = 1'b0         // 1：去掉大部分 forwarding
) (
    `include "ports.svh"
);
    logic [31:0] i_haddr, d_haddr;
    logic [1:0]  i_htrans, d_htrans;
    logic [2:0]  d_hsize;
    logic        i_hready, d_hready, d_hwrite;
    logic [3:0]  d_strobe;
    // AHB 只说“多大”，不说“哪几个字节”，要自己从地址的低两位推出来
    assign d_strobe = (d_hsize == 3'd0) ? 4'b0001 << d_haddr[1:0] :
                      (d_hsize == 3'd1) ? 4'b0011 << d_haddr[1:0] : 4'b1111;

    logic unused;
    ahb_port #(.W(1))  u_i (.clk, .rst, .htrans (i_htrans[1]), .hready (i_hready), .haddr (i_haddr), .hinfo (1'b0),
                            .req (i_req), .gnt (i_gnt), .addr (i_addr), .info (unused), .rvalid (i_rvalid));
    ahb_port #(.W(5))  u_d (.clk, .rst, .htrans (d_htrans[1]), .hready (d_hready), .haddr (d_haddr), .hinfo ({d_hwrite, d_strobe}),
                            .req (d_req), .gnt (d_gnt), .addr (d_addr), .info ({d_we, d_be}), .rvalid (d_rvalid));

    hazard3_cpu_2port #(
        .RESET_VECTOR (32'd0), .MTVEC_INIT (32'd0),
        .EXTENSION_A (0), .EXTENSION_C (0), .EXTENSION_M (int'(MULDIV)),
        .CSR_M_MANDATORY (int'(TRAPS)), .CSR_M_TRAP (int'(TRAPS)), .CSR_COUNTER (0),
        .MUL_FAST (int'(MULDIV && FAST)), .MUL_FASTER (int'(MULDIV && FAST)), .MULH_FAST (int'(MULDIV && FAST)),
        .FAST_BRANCHCMP (int'(FAST)), .MULDIV_UNROLL (FAST ? 2 : 1), .BRANCH_PREDICTOR (int'(BTB)),
        .REDUCED_BYPASS (int'(REDUCED_BYPASS))
    ) u_core (
        .clk, .clk_always_on (clk), .rst_n (!rst),
        .pwrup_req (), .pwrup_ack (1'b1), .clk_en (), .unblock_out (), .unblock_in (1'b0),
`ifdef RETIRE
        .rvfi_valid (ret_valid), .rvfi_pc_rdata (ret_pc), .rvfi_insn (ret_insn),
        .rvfi_rd_addr (ret_rd), .rvfi_rd_wdata (ret_rd_data),
        .rvfi_order (), .rvfi_trap (), .rvfi_halt (), .rvfi_intr (), .rvfi_mode (), .rvfi_ixl (),
        .rvfi_rs1_addr (), .rvfi_rs2_addr (), .rvfi_rs1_rdata (), .rvfi_rs2_rdata (), .rvfi_pc_wdata (),
        .rvfi_mem_addr (), .rvfi_mem_rmask (), .rvfi_mem_wmask (), .rvfi_mem_rdata (), .rvfi_mem_wdata (),
`endif
        .i_haddr, .i_hwrite (), .i_htrans, .i_hsize (), .i_hburst (), .i_hprot (), .i_hmastlock (), .i_hmaster (),
        .i_hready, .i_hresp (1'b0), .i_hwdata (), .i_hrdata (i_rdata),
        .d_haddr, .d_hwrite, .d_htrans, .d_hsize, .d_hburst (), .d_hprot (), .d_hmastlock (), .d_hmaster (), .d_hexcl (),
        .d_hready, .d_hresp (1'b0), .d_hexokay (1'b1), .d_hwdata (d_wdata), .d_hrdata (d_rdata),
        .fence_i_vld (), .fence_d_vld (), .fence_rdy (1'b1),
        .dbg_req_halt (1'b0), .dbg_req_halt_on_reset (1'b0), .dbg_req_resume (1'b0), .dbg_halted (), .dbg_running (),
        .dbg_data0_rdata (32'd0), .dbg_data0_wdata (), .dbg_data0_wen (),
        .dbg_instr_data (32'd0), .dbg_instr_data_vld (1'b0), .dbg_instr_data_rdy (),
        .dbg_instr_caught_exception (), .dbg_instr_caught_ebreak (),
        .dbg_sbus_addr (32'd0), .dbg_sbus_write (1'b0), .dbg_sbus_size (2'd0), .dbg_sbus_vld (1'b0),
        .dbg_sbus_rdy (), .dbg_sbus_err (), .dbg_sbus_wdata (32'd0), .dbg_sbus_rdata (),
        .mhartid_val (32'd0), .eco_version (4'd0), .irq (1'b0), .soft_irq (1'b0), .timer_irq (1'b0)
    );
endmodule

// 一个 AHB 主口 → req / gnt / rvalid。地址拍收下之后存储器没有马上 gnt，就把请求记住，替它继续举着。
module ahb_port #(
    parameter int W = 1                         // 跟着地址走的别的信号有几位
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         htrans,
    output logic         hready,
    input  logic [31:0]  haddr,
    input  logic [W-1:0] hinfo,
    output logic         req,
    input  logic         gnt,
    output logic [31:0]  addr,
    output logic [W-1:0] info,
    input  logic         rvalid
);
    logic         busy, waiting;                // 数据拍还没有完成；记着一个存储器还没有收的请求
    logic [31:0]  addr_q;
    logic [W-1:0] info_q;
    assign hready = !busy || rvalid;
    assign req    = waiting || (htrans && hready);
    assign addr   = waiting ? addr_q : haddr;
    assign info   = waiting ? info_q : hinfo;
    always_ff @(posedge clk) begin
        if (rst) begin
            busy    <= 1'b0;
            waiting <= 1'b0;
        end else begin
            if (hready) busy <= htrans;
            waiting <= req && !gnt;
        end
        if (hready) begin
            addr_q <= haddr;
            info_q <= hinfo;
        end
    end
endmodule
