// SERV 的转接头。两个口都是 Wishbone 的样子：cyc 拉高，地址保持不变，直到 ack。
// 同一时刻最多只有一个口在用，每个口最多只有一次访问在路上。
// W 是数据通路的宽度：1 就是一位一位地算；4 是它的“快速版”，每个周期算 4 位。
module dut #(
    parameter int W   = 1,
    parameter bit CSR = 1'b0                    // 要不要 CSR 和 trap（mstatus、mtvec、mepc、mcause）
) (
    `include "ports.svh"
);
    logic ibus_cyc, dbus_cyc, i_sent, d_sent;
    assign i_req = ibus_cyc && !i_sent;         // 交给存储器一次就够了，然后等应答
    assign d_req = dbus_cyc && !d_sent;

    always_ff @(posedge clk) begin
        if (rst)                 i_sent <= 1'b0;
        else if (i_req && i_gnt) i_sent <= 1'b1;
        else if (i_rvalid)       i_sent <= 1'b0;
        if (rst)                 d_sent <= 1'b0;
        else if (d_req && d_gnt) d_sent <= 1'b1;
        else if (d_rvalid)       d_sent <= 1'b0;
    end

    /* verilator lint_off PINCONNECTEMPTY */
    serv_rf_top #(
        .RESET_PC (32'd0), .W (W), .WITH_CSR (int'(CSR))
`ifdef RETIRE
        , .DEBUG (1'b1)
`endif
    ) u_core (
        .clk, .i_rst (rst), .i_timer_irq (1'b0),
        .o_ibus_adr (i_addr), .o_ibus_cyc (ibus_cyc), .i_ibus_rdt (i_rdata), .i_ibus_ack (i_rvalid),
        .o_dbus_adr (d_addr), .o_dbus_dat (d_wdata), .o_dbus_sel (d_be), .o_dbus_we (d_we), .o_dbus_cyc (dbus_cyc),
        .i_dbus_rdt (d_rdata), .i_dbus_ack (d_rvalid),
        .o_ext_rs1 (), .o_ext_rs2 (), .o_ext_funct3 (), .i_ext_rd (32'd0), .i_ext_ready (1'b0), .o_mdu_valid ()
`ifdef RETIRE
        , .rvfi_valid (ret_valid), .rvfi_pc_rdata (ret_pc), .rvfi_insn (ret_insn),
        .rvfi_rd_addr (ret_rd), .rvfi_rd_wdata (ret_rd_data),
        .rvfi_order (), .rvfi_trap (), .rvfi_halt (), .rvfi_intr (), .rvfi_mode (), .rvfi_ixl (),
        .rvfi_rs1_addr (), .rvfi_rs2_addr (), .rvfi_rs1_rdata (), .rvfi_rs2_rdata (), .rvfi_pc_wdata (),
        .rvfi_mem_addr (), .rvfi_mem_rmask (), .rvfi_mem_wmask (), .rvfi_mem_rdata (), .rvfi_mem_wdata ()
`endif
    );
    /* verilator lint_on PINCONNECTEMPTY */
endmodule
