// 计数器的一段，直接点名用哪几个单元。功能和 rtl2/count_seg.sv 一样。
// 同样的结构写成一般的 RTL 交给工具，ABC 会先把它拆成与门和反相器的图再重新拼，存反码省下来的反相器又长了回来：
// 一位 23 µm²；照下面这样点名，一位 15 µm²，进位、加 1、装入都在里面。
module count_seg #(parameter int W = 8) (
    input  logic         clk,
    input  logic         en,
    input  logic         load,
    input  logic [W-1:0] dx,                            // 要装入的数，双数位已经取反
    output logic [W-1:0] q,
    output logic         full                           // 全是 1：再加 1 就要进到下一段
);
    logic         load_n;
    logic [W-1:0] s, sd, c, x;
    sky130_fd_sc_hd__inv_2 u_ln (.A (load), .Y (load_n));
    gated_reg #(W) u_s (.clk, .en, .d (sd), .q (s));
    for (genvar i = 0; i < W; i++) begin : g_bit
        if (i == 0) begin : g_first
            sky130_fd_sc_hd__inv_1 u_c (.A (s[0]), .Y (c[0]));
            assign x[0] = s[0];
            assign q[0] = s[0];
        end else if (i % 2 == 0) begin : g_even
            sky130_fd_sc_hd__nand2_1 u_c (.A (s[i]), .B (c[i-1]), .Y (c[i]));
            sky130_fd_sc_hd__o21ai_1 u_x (.A1 (s[i]), .A2 (c[i-1]), .B1 (c[i]), .Y (x[i]));
            assign q[i] = s[i];
        end else begin : g_odd
            sky130_fd_sc_hd__nor2_1  u_c (.A (s[i]), .B (c[i-1]), .Y (c[i]));
            sky130_fd_sc_hd__a21oi_1 u_x (.A1 (s[i]), .A2 (c[i-1]), .B1 (c[i]), .Y (x[i]));
            assign q[i] = !s[i];
        end
        sky130_fd_sc_hd__o22ai_1 u_d (.A1 (x[i]), .A2 (load), .B1 (dx[i]), .B2 (load_n), .Y (sd[i]));
    end
    assign full = c[W-1];                               // 段长都是双数，最后一位是单数位，进位高有效
endmodule
