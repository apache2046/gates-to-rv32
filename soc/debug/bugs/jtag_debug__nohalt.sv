// 故意写错的版本：haltreq 忘了接出去
// 调试：JTAG 引脚 → DTM → 过桥 → Debug Module → 处理器的调试口。
//   tck 域：jtag_dtm.sv（里面有 jtag_tap.sv）          clk 域：debug_module.sv（里面有 debug_sba.sv）
//   两个时钟之间只有一处来往，全部在 dmi_cdc.sv 里
module jtag_debug (
    input  logic               clk,
    input  logic               rst,                 // 只复位调试部分；系统复位时它要保持工作
    output logic               ndmreset,            // 调试器要求复位整个系统
    // JTAG 引脚
    input  logic               tck,
    input  logic               tms,
    input  logic               tdi,
    output logic               tdo,
    // mbus 主设备：不停机读写内存
    output mbus_pkg::req_t     m_req,
    input  mbus_pkg::rsp_t     m_rsp,
    // 处理器的调试口，含义见 core_sys.sv
    output logic               dbg_haltreq,
    output logic               dbg_resumereq,
    input  logic               dbg_halted,
    output logic               dbg_cmd_valid,
    input  logic               dbg_cmd_ready,
    output sys_pkg::dbg_cmd_t  dbg_cmd,
    input  logic               dbg_rsp_valid,
    input  logic [31:0]        dbg_rsp_data,
    input  logic               dbg_rsp_err
);
    logic        start, write, busy;                // tck 域
    logic [6:0]  addr, last_addr;
    logic [31:0] wdata, rdata;
    jtag_dtm u_dtm (.tck, .tms, .tdi, .tdo, .start, .write, .addr, .wdata, .busy, .last_addr, .rdata);

    logic        dmi_valid, dmi_write;              // clk 域
    logic [6:0]  dmi_addr;
    logic [31:0] dmi_wdata, dmi_rdata;
    dmi_cdc u_cdc (.tck, .start, .write, .addr, .wdata, .busy, .last_addr, .rdata,
                   .clk, .rst, .dmi_valid, .dmi_write, .dmi_addr, .dmi_wdata, .dmi_rdata);

    assign dbg_haltreq = 1'b0;
    debug_module u_dm (
        .clk, .rst, .ndmreset, .dmi_valid, .dmi_write, .dmi_addr, .dmi_wdata, .dmi_rdata,
        .dbg_haltreq(), .dbg_resumereq, .dbg_halted, .dbg_cmd_valid, .dbg_cmd_ready, .dbg_cmd, .dbg_rsp_valid, .dbg_rsp_data, .dbg_rsp_err,
        .m_req, .m_rsp
    );
endmodule
