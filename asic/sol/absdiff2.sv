// |a - b|，再省一点：先比大小（只要进位链，不要和），再做一次加法
//   a > b 时算 a + ~b + 1 = a - b；否则算 a + ~b = a - b - 1，取反正好是 b - a
module absdiff (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic [31:0] y
);
    logic        gt;
    logic [31:0] d;
    assign gt = (a > b);
    assign d  = a + ~b + {31'b0, gt};
    assign y  = d ^ {32{~gt}};
endmodule
