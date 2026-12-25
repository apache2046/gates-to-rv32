// Ibex 的转接头：一根线也不用转，我们的端口本来就是照它的总线约定定的。
// 复位是低电平有效，而且是异步的。复位后从 boot_addr + 0x80 取第一条指令；
// 我们的程序从 0 开始，所以让它从 0xFFFF_FF80 起步，测试台在那里放了一条跳回 0 的 jal。
module dut #(
    parameter int MULDIV    = 0,                // 0 没有乘除法；1 三四个周期的乘法；2 单周期的乘法
    parameter bit BRANCH_ALU = 1'b0,            // 另给分支目标一个加法器
    parameter bit WRITEBACK = 1'b0              // 第三级流水：写回
) (
    `include "ports.svh"
);
    localparam ibex_pkg::rv32m_e M = (MULDIV == 0) ? ibex_pkg::RV32MNone :
                                     (MULDIV == 1) ? ibex_pkg::RV32MFast : ibex_pkg::RV32MSingleCycle;
    /* verilator lint_off PINCONNECTEMPTY */
    ibex_top #(
        .RV32M (M), .BranchTargetALU (BRANCH_ALU), .WritebackStage (WRITEBACK), .RegFile (ibex_pkg::RegFileFPGA)
    ) u_core (
        .clk_i (clk), .rst_ni (!rst), .scan_rst_ni (1'b1), .test_en_i (1'b0), .ram_cfg_i ('0),
        .hart_id_i (32'd0), .boot_addr_i (32'hffff_ff00), .fetch_enable_i (ibex_pkg::IbexMuBiOn),
        .instr_req_o (i_req), .instr_gnt_i (i_gnt), .instr_rvalid_i (i_rvalid), .instr_addr_o (i_addr),
        .instr_rdata_i (i_rdata), .instr_rdata_intg_i (7'd0), .instr_err_i (1'b0),
        .data_req_o (d_req), .data_gnt_i (d_gnt), .data_rvalid_i (d_rvalid), .data_we_o (d_we), .data_be_o (d_be),
        .data_addr_o (d_addr), .data_wdata_o (d_wdata), .data_wdata_intg_o (),
        .data_rdata_i (d_rdata), .data_rdata_intg_i (7'd0), .data_err_i (1'b0),
        .irq_software_i (1'b0), .irq_timer_i (1'b0), .irq_external_i (1'b0), .irq_fast_i (15'd0), .irq_nm_i (1'b0),
        .scramble_key_valid_i (1'b0), .scramble_key_i ('0), .scramble_nonce_i ('0), .scramble_req_o (),
        .debug_req_i (1'b0), .crash_dump_o (), .double_fault_seen_o (),
`ifdef RETIRE
        .rvfi_valid (ret_valid), .rvfi_pc_rdata (ret_pc), .rvfi_insn (ret_insn),
        .rvfi_rd_addr (ret_rd), .rvfi_rd_wdata (ret_rd_data),
        .rvfi_order (), .rvfi_trap (), .rvfi_halt (), .rvfi_intr (), .rvfi_mode (), .rvfi_ixl (),
        .rvfi_rs1_addr (), .rvfi_rs2_addr (), .rvfi_rs3_addr (), .rvfi_rs1_rdata (), .rvfi_rs2_rdata (), .rvfi_rs3_rdata (),
        .rvfi_pc_wdata (), .rvfi_mem_addr (), .rvfi_mem_rmask (), .rvfi_mem_wmask (), .rvfi_mem_rdata (), .rvfi_mem_wdata (),
        .rvfi_ext_pre_mip (), .rvfi_ext_post_mip (), .rvfi_ext_nmi (), .rvfi_ext_nmi_int (), .rvfi_ext_debug_req (),
        .rvfi_ext_debug_mode (), .rvfi_ext_rf_wr_suppress (), .rvfi_ext_mcycle (), .rvfi_ext_mhpmcounters (),
        .rvfi_ext_mhpmcountersh (), .rvfi_ext_ic_scr_key_valid (), .rvfi_ext_irq_valid (),
`endif
        .alert_minor_o (), .alert_major_internal_o (), .alert_major_bus_o (), .core_sleep_o ()
    );
    /* verilator lint_on PINCONNECTEMPTY */
endmodule

// Ibex 把“和工艺有关的单元”都包在 prim_* 里，自己不写：换一种工艺，只换这几个文件。
// 我们用到的四种，在这里给出最普通的写法（Ibex 自己的通用版叫 prim_generic_*，内容相同）。
module prim_buf #(
    parameter int Width = 1
) (
    input  logic [Width-1:0] in_i,
    output logic [Width-1:0] out_o
);
    assign out_o = in_i;
endmodule

module prim_flop #(
    parameter int               Width      = 1,
    parameter logic [Width-1:0] ResetValue = 0
) (
    input  logic             clk_i,
    input  logic             rst_ni,
    input  logic [Width-1:0] d_i,
    output logic [Width-1:0] q_o
);
    always_ff @(posedge clk_i or negedge rst_ni)
        if (!rst_ni) q_o <= ResetValue;
        else         q_o <= d_i;
endmodule

// 时钟门控。这里只让时钟一直走着：Ibex 睡着（wfi）时才会关它，而我们的程序没有 wfi；
// 在 FPGA 上，给时钟网络加一道门也是要避免的
module prim_clock_gating (
    input  logic clk_i,
    input  logic en_i,
    input  logic test_en_i,
    output logic clk_o
);
    logic unused;
    assign unused = en_i ^ test_en_i;
    assign clk_o  = clk_i;
endmodule
