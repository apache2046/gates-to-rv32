// 计数器的一段：时钟来了，要么装入一个数，要么加 1。段长是双数，至少 4 位。
// 单数位存反码。这样进位一级是与非、下一级是或非，轮流来，一个反相器也不用；同一个门既是进位，又是半和的一半：
//     双数位   cn = !(q & c)         和的反 = !((q | c) & cn)      两个门，8.8 µm²
//     单数位   c  = !(qn | cn)       和     = !((qn & cn) | c)     两个门，8.8 µm²
// 综合时换成 cells/count_seg_sky130.sv，单元一个一个点名；仿真和形式验证用这一份。
module count_seg #(parameter int W = 8) (
    input  logic         clk,
    input  logic         en,
    input  logic         load,
    input  logic [W-1:0] dx,                            // 要装入的数，双数位已经取反
    output logic [W-1:0] q,
    output logic         full                           // 全是 1：再加 1 就要进到下一段
);
    logic [W-1:0] s, sd, c;                             // s：存着的样子；c：往左送的进位，双数位低有效，单数位高有效
    gated_reg #(W) u_s (.clk, .en, .d (sd), .q (s));
    for (genvar i = 0; i < W; i++) begin : g_bit
        logic x;
        if (i == 0) begin : g_first
            assign c[0] = !s[0];
            assign x    = s[0];
            assign q[0] = s[0];
        end else if (i % 2 == 0) begin : g_even
            assign c[i] = !(s[i] && c[i-1]);
            assign x    = !((s[i] || c[i-1]) && c[i]);
            assign q[i] = s[i];
        end else begin : g_odd
            assign c[i] = !(s[i] || c[i-1]);
            assign x    = !((s[i] && c[i-1]) || c[i]);
            assign q[i] = !s[i];
        end
        assign sd[i] = !((x || load) && (dx[i] || !load));
    end
    assign full = c[W-1];
endmodule
