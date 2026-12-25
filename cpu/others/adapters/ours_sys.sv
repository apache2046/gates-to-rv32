// 我们自己的 core_sys 的转接头。它的总线有两点和这里的端口不同：
//   · 请求（a_）、写数据（w_）、应答（r_）分成三组，各自握手；
//   · 带 cache 的时候一次要一整行（burst）：一个请求，a_len + 1 个字。这里把它拆成一个一个的字，
//     存储器每个周期收得下一个，所以拆开并不多花时间。写也一样，不过整个 burst 只回一个应答。
// 它一次只有一笔事务在路上，上一笔的应答收完了才发下一笔。
module dut #(
    parameter bit HIGH     = 1'b0,              // 1：程序放在 0x8000_0000。它只对那以上的地址用 cache，往下都当作设备
    parameter bit M_EXT    = 1'b0,
    parameter bit FAST_MUL = 1'b0,
    parameter int BPRED    = 0,
    parameter int IC_BYTES = 0,
    parameter int DC_BYTES = 0
) (
    `include "ports.svh"
);
    logic            ia_valid, ia_ready, ir_last;
    logic            da_valid, da_ready, da_write, dw_valid, dw_ready, dr_valid, dr_last;
    logic [31:0]     ia_addr, da_addr;
    logic [7:0]      ia_len, da_len;
    sys_pkg::retire_t ret;

    // 取指：第一个字当拍直接送出去，其余的由计数器接着送
    logic [7:0]  i_left, i_wait;                // 还有几个字没有请求；第一个之后还要等几个应答
    logic [31:0] i_next;
    assign i_req    = (i_left != 8'd0) || ia_valid;
    assign i_addr   = (i_left != 8'd0) ? i_next : ia_addr;
    assign ia_ready = i_gnt && (i_left == 8'd0);
    assign ir_last  = (i_wait == 8'd0);
    always_ff @(posedge clk) begin
        if (rst) begin
            i_left <= 8'd0;
            i_wait <= 8'd0;
        end else if (ia_valid && ia_ready) begin
            i_left <= ia_len;
            i_wait <= ia_len;
            i_next <= ia_addr + 32'd4;
        end else begin
            if (i_left != 8'd0 && i_gnt) begin
                i_left <= i_left - 8'd1;
                i_next <= i_next + 32'd4;
            end
            if (i_rvalid && i_wait != 8'd0) i_wait <= i_wait - 8'd1;
        end
    end

    // 访存：写的时候，请求和第一个数据都到齐了才送
    logic [7:0]  d_left, d_wait;
    logic [31:0] d_next;
    logic        d_writing;                     // 正在路上的这一笔是写
    assign d_req    = (d_left != 8'd0) ? !d_writing || dw_valid : da_valid && (!da_write || dw_valid);
    assign d_we     = (d_left != 8'd0) ? d_writing : da_write;
    assign d_addr   = (d_left != 8'd0) ? d_next : da_addr;
    assign da_ready = d_req && d_gnt && (d_left == 8'd0);
    assign dw_ready = d_req && d_gnt && d_we;
    assign dr_last  = (d_wait == 8'd0);
    assign dr_valid = d_rvalid && (dr_last || !d_writing);
    always_ff @(posedge clk) begin
        if (rst) begin
            d_left    <= 8'd0;
            d_wait    <= 8'd0;
            d_writing <= 1'b0;
        end else if (da_valid && da_ready) begin
            d_left    <= da_len;
            d_wait    <= da_len;
            d_next    <= da_addr + 32'd4;
            d_writing <= da_write;
        end else begin
            if (d_left != 8'd0 && d_req && d_gnt) begin
                d_left <= d_left - 8'd1;
                d_next <= d_next + 32'd4;
            end
            if (d_rvalid && d_wait != 8'd0) d_wait <= d_wait - 8'd1;
        end
    end

    /* verilator lint_off PINCONNECTEMPTY */
    core_sys #(
        .RESET_PC (HIGH ? 32'h8000_0000 : 32'd0), .M_EXT (M_EXT), .A_EXT (1'b0), .C_EXT (1'b0), .U_MODE (1'b0), .BPRED (BPRED),
        .IC_BYTES (IC_BYTES), .DC_BYTES (DC_BYTES), .DC_WBUF (0), .FAST_MUL (FAST_MUL), .DEBUG (1'b0)
    ) u_core (
        .clk, .rst,
        .ibus_a_valid (ia_valid), .ibus_a_ready (ia_ready), .ibus_a_addr (ia_addr), .ibus_a_len (ia_len),
        .ibus_r_valid (i_rvalid), .ibus_r_ready (), .ibus_r_data (i_rdata), .ibus_r_err (1'b0), .ibus_r_last (ir_last),
        .dbus_a_valid (da_valid), .dbus_a_ready (da_ready), .dbus_a_addr (da_addr), .dbus_a_write (da_write), .dbus_a_len (da_len),
        .dbus_w_valid (dw_valid), .dbus_w_ready (dw_ready), .dbus_w_data (d_wdata), .dbus_w_strb (d_be), .dbus_w_last (),
        .dbus_r_valid (dr_valid), .dbus_r_ready (), .dbus_r_data (d_rdata), .dbus_r_err (1'b0), .dbus_r_last (dr_last),
        .irq_software (1'b0), .irq_timer (1'b0), .irq_external (1'b0), .mtime (64'd0),
        .dbg_haltreq (1'b0), .dbg_resumereq (1'b0), .dbg_halted (), .dbg_cmd_valid (1'b0), .dbg_cmd_ready (), .dbg_cmd ('0),
        .dbg_rsp_valid (), .dbg_rsp_data (), .dbg_rsp_err (), .perf (), .ret
    );
    /* verilator lint_on PINCONNECTEMPTY */
`ifdef RETIRE
    assign ret_valid   = ret.valid;
    assign ret_pc      = ret.pc;
    assign ret_insn    = ret.insn;
    assign ret_rd      = ret.rd;
    assign ret_rd_data = ret.rd_data;
`endif
endmodule
