// 换一颗核。模块的名字、参数、端口都和 cpu/sys 的 core_sys 一样，里面装的却是多周期处理器 core_multi，
// 所以 soc_top.sv 一个字也不用改，只是编译时换几个文件（alt/multi.f）。
// core_multi 只有一个存储器端口，取指和访存轮流用；它只认 RV32I：没有中断、没有 CSR、没有 cache。
module core_sys #(
    parameter logic [31:0] RESET_PC = 32'h8000_0000,
    parameter bit          M_EXT = 1'b0, A_EXT = 1'b0, C_EXT = 1'b0, U_MODE = 1'b0, DC_WRITEBACK = 1'b0, FAST_MUL = 1'b0, CUSTOM = 1'b0, DEBUG = 1'b0,
    parameter int          BPRED = 0, BTB_ENTRIES = 0, PHT_ENTRIES = 0, IC_BYTES = 0, IC_WAYS = 0, IC_LINE_BYTES = 0, DC_BYTES = 0, DC_WAYS = 0, DC_LINE_BYTES = 0, DC_WBUF = 0
) (
    input  logic               clk,
    input  logic               rst,
    output logic               ibus_a_valid,
    input  logic               ibus_a_ready,
    output logic [31:0]        ibus_a_addr,
    output logic [7:0]         ibus_a_len,
    input  logic               ibus_r_valid,
    output logic               ibus_r_ready,
    input  logic [31:0]        ibus_r_data,
    input  logic               ibus_r_err,
    input  logic               ibus_r_last,
    output logic               dbus_a_valid,
    input  logic               dbus_a_ready,
    output logic [31:0]        dbus_a_addr,
    output logic               dbus_a_write,
    output logic [7:0]         dbus_a_len,
    output logic               dbus_w_valid,
    input  logic               dbus_w_ready,
    output logic [31:0]        dbus_w_data,
    output logic [3:0]         dbus_w_strb,
    output logic               dbus_w_last,
    input  logic               dbus_r_valid,
    output logic               dbus_r_ready,
    input  logic [31:0]        dbus_r_data,
    input  logic               dbus_r_err,
    input  logic               dbus_r_last,
    input  logic               irq_software,
    input  logic               irq_timer,
    input  logic               irq_external,
    input  logic [63:0]        mtime,
    input  logic               dbg_haltreq,
    input  logic               dbg_resumereq,
    output logic               dbg_halted,
    input  logic               dbg_cmd_valid,
    output logic               dbg_cmd_ready,
    input  sys_pkg::dbg_cmd_t  dbg_cmd,
    output logic               dbg_rsp_valid,
    output logic [31:0]        dbg_rsp_data,
    output logic               dbg_rsp_err,
    output sys_pkg::perf_t     perf,
    output sys_pkg::retire_t   ret
);
    logic        mem_valid, mem_ready, halt, illegal;
    logic [31:0] mem_addr, mem_wdata, mem_rdata;
    logic [3:0]  mem_wstrb;
    rv_pkg::retire_t r;
    core_multi #(.RESET_PC(RESET_PC)) u_core (
        .clk, .rst, .mem_valid, .mem_ready, .mem_addr, .mem_wdata, .mem_wstrb, .mem_rdata, .halt, .illegal, .ret(r)
    );

    // ── 核说的是 mem_valid / mem_ready，系统说的是 mbus：中间放一个适配器 ──
    // core_multi 给出的地址总是对齐到字，要哪几个字节由 mem_wstrb 说。内存这样就够了，串口却不够：它的寄存器一个占一个字节，
    // 要看地址的低两位才知道碰的是哪一个。完整的地址在退休记录里有（程序 sw/apps/bytereg 专门查这一点）
    mem2mbus u_adapt (
        .clk, .rst, .mem_valid, .mem_ready, .mem_addr({mem_addr[31:2], r.mem_addr[1:0]}), .mem_wdata, .mem_wstrb, .mem_rdata,
        .a_valid(dbus_a_valid), .a_ready(dbus_a_ready), .a_addr(dbus_a_addr), .a_write(dbus_a_write), .a_len(dbus_a_len),
        .w_valid(dbus_w_valid), .w_ready(dbus_w_ready), .w_data(dbus_w_data), .w_strb(dbus_w_strb), .w_last(dbus_w_last),
        .r_valid(dbus_r_valid), .r_ready(dbus_r_ready), .r_data(dbus_r_data)
    );

    // ── 没有的功能：取指口不用，调试口不理 ──
    assign {ibus_a_valid, ibus_a_addr, ibus_a_len, ibus_r_ready} = '0;
    assign {dbg_halted, dbg_cmd_ready, dbg_rsp_valid, dbg_rsp_data, dbg_rsp_err} = '0;
    assign ret = r;                                         // 两个包里的退休记录，每一位的含义都相同
    always_comb begin
        perf        = '0;
        perf.retire = r.valid;
    end
endmodule
