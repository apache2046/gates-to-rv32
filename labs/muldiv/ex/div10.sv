// 练习：16 位无符号数除以 10，给出商和余数。不许用 / 和 %，也不要例化除法器
module div10 (
    input  logic [15:0] x,
    output logic [15:0] q,
    output logic [3:0]  r
);
    // 正文里 8 位的办法原样搬过来：小的数都对，大一点就错了
    logic [31:0] prod;
    assign prod = x * 16'd205;
    assign q    = {5'b0, prod[21:11]};
    assign r    = 4'd0;                 // 余数还没有做

    logic unused;
    assign unused = &{1'b0, prod[31:22], prod[10:0]};
endmodule
