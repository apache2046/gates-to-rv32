// 检查：count
// 放进去的错误：单数位的半和用错了一根进位线。加 1 的时候，有些数会跳到别处去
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
            sky130_fd_sc_hd__a21oi_1 u_x (.A1 (s[i]), .A2 (c[i-1]), .B1 (c[i-1]), .Y (x[i]));      // 错在这里：半和少看了自己这一位的进位
            assign q[i] = !s[i];
        end
        sky130_fd_sc_hd__o22ai_1 u_d (.A1 (x[i]), .A2 (load), .B1 (dx[i]), .B2 (load_n), .Y (sd[i]));
    end
    assign full = c[W-1];                               // 段长都是双数，最后一位是单数位，进位高有效
endmodule
