// 参考答案 ripple：全加器的三个输入都取反，两个输出也正好都取反（自对偶）。
// 偶数位收正的，吐出反的。
// 奇数位收反的，吐出正的：a、b 各加一个反相器，进位本来就是反的。
// 每两位 3 个反相器：奇数位的 a、b 两个，偶数位的 s 一个。
(* blackbox *)
module hand__fan_1 (
    input  logic A, B, CI,
    output logic CON, SN
);
endmodule

module ripple16 (
    input  logic [15:0] a, b,
    input  logic        ci,
    output logic [15:0] s,
    output logic        co
);
    logic [16:0] c;                       // 偶数位的 c 是正的，奇数位的是反的
    logic [15:0] sn;
    assign c[0] = ci;
    assign co   = c[16];                  // 第 15 位是奇数位，吐出来的是正的
    for (genvar i = 0; i < 16; i++) begin : g
        if (i % 2 == 0) begin : even
            hand__fan_1 u (.A (a[i]), .B (b[i]), .CI (c[i]),
                           .CON (c[i + 1]), .SN (sn[i]));
            assign s[i] = ~sn[i];
        end else begin : odd
            hand__fan_1 u (.A (~a[i]), .B (~b[i]), .CI (c[i]),
                           .CON (c[i + 1]), .SN (sn[i]));
            assign s[i] = sn[i];
        end
    end
endmodule
