// |a - b|：只做一次减法。不够减时差是负数，按补码的规矩取反加一，就是它的绝对值
module absdiff (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic [31:0] y
);
    logic [32:0] d;                 // 多留一位：d[32] = 1 表示不够减
    assign d = {1'b0, a} - {1'b0, b};
    assign y = (d[31:0] ^ {32{d[32]}}) + {31'b0, d[32]};
endmodule
