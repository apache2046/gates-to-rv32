// 练习 ripple：16 位行波进位加法器，用输出反相的全加器 hand__fan_1 搭。
// 下面这份算得对：每一位都把两个反相的输出再反回来。可是进位每过一位要多过一个反相器，一共用了 32 个。
// 改成：进位路上一个反相器也没有，反相器总共不超过 24 个。只许用 hand__fan_1 和 ~。
// 检查：make ex-ripple
(* blackbox *)
module hand__fan_1 (input logic A, input logic B, input logic CI, output logic CON, output logic SN);
endmodule

module ripple16 (
    input  logic [15:0] a, b,
    input  logic        ci,
    output logic [15:0] s,
    output logic        co
);
    logic [16:0] c;
    logic [15:0] con, sn;
    assign c[0] = ci;
    assign co   = c[16];
    for (genvar i = 0; i < 16; i++) begin : g
        hand__fan_1 u (.A (a[i]), .B (b[i]), .CI (c[i]), .CON (con[i]), .SN (sn[i]));
        assign c[i + 1] = ~con[i];
        assign s[i]     = ~sn[i];
    end
endmodule
