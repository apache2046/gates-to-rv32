// 判断两个 32 位数是否相等的两种写法。综合的时候各当一个顶层来量

// 先相减，再看差是不是 0：要等进位走完
module eq32_sub (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic        eq
);
    logic [31:0] diff;
    assign diff = a - b;
    assign eq   = (diff == 32'd0);
endmodule

// 逐位比，再问“有没有哪一位不同”：没有进位，所有位同时出结果
module eq32_xor (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic        eq
);
    assign eq = ~|(a ^ b);
endmodule
