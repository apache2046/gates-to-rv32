// 参考答案：16 位无符号数除以 10。x ÷ 10 = x × 52429 ÷ 2^19，对 0 – 65535 全都精确
module div10 (
    input  logic [15:0] x,
    output logic [15:0] q,
    output logic [3:0]  r
);
    logic [31:0] prod;
    logic [15:0] ten_q, rest;

    assign prod  = x * 16'd52429;                       // 65535 × 52429 小于 2^32，32 位够
    assign q     = {3'b0, prod[31:19]};
    assign ten_q = (q << 3) + (q << 1);                 // 10q = 8q + 2q
    assign rest  = x - ten_q;
    assign r     = rest[3:0];

    logic unused;
    assign unused = &{1'b0, prod[18:0], rest[15:4]};
endmodule
