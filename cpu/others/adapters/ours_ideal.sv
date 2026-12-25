// core_single、core_pipe、core_trap 的转接头。这三颗是教学用的，它们要求存储器“给出地址，当个周期就读到数据”，
// 也没有办法让它们等，所以只能配 --lat 0 的理想存储器。装哪一颗由宏 CORE 指定。
module dut (
    `include "ports.svh"
);
    logic [31:0]     imem_addr, imem_rdata, dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]      dmem_wstrb;
    logic            dmem_re, halt, illegal;
    logic            irq_software, irq_timer, irq_external;
    logic [63:0]     mtime;
    rv_pkg::retire_t ret;
    assign {irq_software, irq_timer, irq_external} = 3'b000;
    assign mtime = 64'd0;

    assign i_req      = !rst;
    assign i_addr     = imem_addr;
    assign imem_rdata = i_rdata;
    assign d_req      = (dmem_re || d_we) && !rst;
    assign d_addr     = dmem_addr;
    assign d_we       = (dmem_wstrb != 4'b0000);
    assign d_be       = dmem_wstrb;
    assign d_wdata    = dmem_wdata;
    assign dmem_rdata = d_rdata;

    `CORE #(.RESET_PC(32'd0)) u_core (.*);      // .* 只接这颗核真有的端口
`ifdef RETIRE
    assign ret_valid   = ret.valid;
    assign ret_pc      = ret.pc;
    assign ret_insn    = ret.insn;
    assign ret_rd      = ret.rd;
    assign ret_rd_data = ret.rd_data;
`endif
endmodule
