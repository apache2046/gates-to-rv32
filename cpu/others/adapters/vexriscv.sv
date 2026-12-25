// VexRiscv 的转接头。这一份 Verilog 是给 LiteX 生成的，两个口在生成时就套上了 Wishbone：
// 一次访问从 cyc 拉高到 ack 结束，中间不能发下一次。所以接同步 RAM 时，它最快也要两个周期才取得到一条指令。
// 同一颗核生成时换成流水的总线，会快得多：这是“这一份配置”的数字，不是 VexRiscv 的上限。
module dut (
    `include "ports.svh"
);
    logic        i_cyc, d_cyc, i_sent, d_sent;
    logic [29:0] i_adr, d_adr;
    assign i_req  = i_cyc && !i_sent;
    assign i_addr = {i_adr, 2'b00};
    assign d_req  = d_cyc && !d_sent;
    assign d_addr = {d_adr, 2'b00};
    always_ff @(posedge clk) begin
        if (rst)                 i_sent <= 1'b0;
        else if (i_req && i_gnt) i_sent <= 1'b1;
        else if (i_rvalid)       i_sent <= 1'b0;
        if (rst)                 d_sent <= 1'b0;
        else if (d_req && d_gnt) d_sent <= 1'b1;
        else if (d_rvalid)       d_sent <= 1'b0;
    end

    VexRiscv u_core (
        .clk, .reset (rst), .externalResetVector (32'd0),
        .timerInterrupt (1'b0), .softwareInterrupt (1'b0), .externalInterruptArray (32'd0),
        .iBusWishbone_CYC (i_cyc), .iBusWishbone_STB (), .iBusWishbone_ACK (i_rvalid), .iBusWishbone_WE (),
        .iBusWishbone_ADR (i_adr), .iBusWishbone_DAT_MISO (i_rdata), .iBusWishbone_DAT_MOSI (), .iBusWishbone_SEL (),
        .iBusWishbone_ERR (1'b0), .iBusWishbone_CTI (), .iBusWishbone_BTE (),
        .dBusWishbone_CYC (d_cyc), .dBusWishbone_STB (), .dBusWishbone_ACK (d_rvalid), .dBusWishbone_WE (d_we),
        .dBusWishbone_ADR (d_adr), .dBusWishbone_DAT_MISO (d_rdata), .dBusWishbone_DAT_MOSI (d_wdata), .dBusWishbone_SEL (d_be),
        .dBusWishbone_ERR (1'b0), .dBusWishbone_CTI (), .dBusWishbone_BTE ()
    );

`ifdef RETIRE
    // 生成器特地留下了一组名字不会变的信号，专门给仿真用：lastStage*，就是走出写回级的那条指令。
    // ebreak 会引发异常，不算“走出写回级”，要另外看异常的标记
    assign ret_valid   = u_core.lastStageIsFiring || u_core.CsrPlugin_exceptionPortCtrl_exceptionValidsRegs_writeBack;
    assign ret_pc      = u_core.lastStagePc;
    assign ret_insn    = u_core.lastStageInstruction;
    assign ret_rd      = u_core.lastStageRegFileWrite_valid ? u_core.lastStageRegFileWrite_payload_address : 5'd0;
    assign ret_rd_data = u_core.lastStageRegFileWrite_payload_data;
`endif
endmodule
