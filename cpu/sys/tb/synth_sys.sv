// 综合用的外壳。core_sys 有八百多个端口，任何封装都没有这么多引脚。
//   输入：从一个引脚串行移进一长串触发器，再送给核；
//   输出：先用触发器存一拍，再一层层异或成一位送出去。异或分成几级流水，不会成为最长的路径。
// 这样核的每条路径两头都是触发器，nextpnr 报的频率就是核自己的；多出来的触发器和异或由 flow.py 单独
// 综合一个空壳（EMPTY = 1）量出来，再减掉。
// 退休记录只为验证服务，这里不接，综合时连同产生它的逻辑一起消失。
module synth_sys #(
    parameter bit M_EXT         = 1'b1,
    parameter bit A_EXT         = 1'b1,
    parameter bit C_EXT         = 1'b1,
    parameter bit U_MODE        = 1'b1,
    parameter int BPRED         = 3,
    parameter int BTB_ENTRIES   = 256,
    parameter int PHT_ENTRIES   = 1024,
    parameter int IC_BYTES      = 4096,
    parameter int IC_WAYS       = 2,
    parameter int IC_LINE_BYTES = 16,
    parameter int DC_BYTES      = 4096,
    parameter int DC_WAYS       = 2,
    parameter int DC_LINE_BYTES = 16,
    parameter bit DC_WRITEBACK  = 1'b1,
    parameter int DC_WBUF       = 4,
    parameter bit FAST_MUL      = 1'b1,
    parameter bit DEBUG         = 1'b1,
    parameter bit CUSTOM        = 1'b0,
    parameter bit EMPTY         = 1'b0
) (
    input  logic clk,
    input  logic rst,
    input  logic si,
    output logic so
);
    // 输入信号的总宽度：两条总线 1+1+32+1+1 和 1+1+1+32+1+1，中断 3，时间 64，调试 3+69
    localparam int NI = 36 + 37 + 3 + 64 + 72;
    // 输出：取指口 1+32+8+1，数据口 1+32+1+8+1+32+4+1+1，调试 1+1+1+32+1，性能事件 16
    localparam int NO = 42 + 81 + 36 + 16;
    logic [NI-1:0] in;
    logic [NO-1:0] out, out_q;
    always_ff @(posedge clk) in <= {in[NI-2:0], si};

    generate
        if (EMPTY) begin : g_empty
            // 空壳：输出直接来自输入那串触发器，只剩外壳自己的开销
            assign out = in[NO-1:0];
        end else begin : g_core
            /* verilator lint_off PINCONNECTEMPTY */
            core_sys #(
                .M_EXT(M_EXT), .A_EXT(A_EXT), .C_EXT(C_EXT), .U_MODE(U_MODE), .FAST_MUL(FAST_MUL),
                .BPRED(BPRED), .BTB_ENTRIES(BTB_ENTRIES), .PHT_ENTRIES(PHT_ENTRIES), .DEBUG(DEBUG),
                .CUSTOM(CUSTOM),
                .IC_BYTES(IC_BYTES), .IC_WAYS(IC_WAYS), .IC_LINE_BYTES(IC_LINE_BYTES),
                .DC_BYTES(DC_BYTES), .DC_WAYS(DC_WAYS), .DC_LINE_BYTES(DC_LINE_BYTES),
                .DC_WRITEBACK(DC_WRITEBACK), .DC_WBUF(DC_WBUF)
            ) u_core (
                .clk, .rst,
                .ibus_a_ready (in[0]), .ibus_r_valid (in[1]), .ibus_r_data (in[33:2]),
                .ibus_r_err (in[34]), .ibus_r_last (in[35]),
                .dbus_a_ready (in[36]), .dbus_w_ready (in[37]), .dbus_r_valid (in[38]),
                .dbus_r_data (in[70:39]), .dbus_r_err (in[71]), .dbus_r_last (in[72]),
                .irq_software (in[73]), .irq_timer (in[74]), .irq_external (in[75]),
                .mtime (in[139:76]), .dbg_haltreq (in[140]), .dbg_resumereq (in[141]),
                .dbg_cmd_valid (in[142]), .dbg_cmd (in[211:143]),
                .ibus_a_valid (out[0]), .ibus_a_addr (out[32:1]), .ibus_a_len (out[40:33]),
                .ibus_r_ready (out[41]),
                .dbus_a_valid (out[42]), .dbus_a_addr (out[74:43]), .dbus_a_write (out[75]),
                .dbus_a_len (out[83:76]), .dbus_w_valid (out[84]), .dbus_w_data (out[116:85]),
                .dbus_w_strb (out[120:117]), .dbus_w_last (out[121]), .dbus_r_ready (out[122]),
                .dbg_halted (out[123]), .dbg_cmd_ready (out[124]), .dbg_rsp_valid (out[125]),
                .dbg_rsp_data (out[157:126]), .dbg_rsp_err (out[158]),
                .perf (out[174:159]), .ret ()
            );
            /* verilator lint_on PINCONNECTEMPTY */
        end
    endgenerate

    // 每级把 4 位并成 1 位：175 → 44 → 11 → 3 → 1
    localparam int N1 = (NO + 3) / 4, N2 = (N1 + 3) / 4, N3 = (N2 + 3) / 4;
    logic [N1-1:0] x1;
    logic [N2-1:0] x2;
    logic [N3-1:0] x3;
    logic [4*N1-1:0] p0;
    logic [4*N2-1:0] p1;
    logic [4*N3-1:0] p2;
    assign p0 = {{(4*N1-NO){1'b0}}, out_q};
    assign p1 = {{(4*N2-N1){1'b0}}, x1};
    assign p2 = {{(4*N3-N2){1'b0}}, x2};
    always_ff @(posedge clk) begin
        out_q <= out;
        for (int i = 0; i < N1; i++) x1[i] <= ^p0[4*i +: 4];
        for (int i = 0; i < N2; i++) x2[i] <= ^p1[4*i +: 4];
        for (int i = 0; i < N3; i++) x3[i] <= ^p2[4*i +: 4];
        so <= ^x3;
    end
endmodule
