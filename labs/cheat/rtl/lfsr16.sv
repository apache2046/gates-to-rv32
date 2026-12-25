// 16 位线性反馈移位寄存器：四处抽头异或起来当新的一位，65535 拍才重复。伪随机数、扰码、自测试都用它
module lfsr16 (
    input  logic        clk,
    input  logic        rst,
    input  logic        en,
    output logic [15:0] q
);
    logic fb;
    assign fb = q[15] ^ q[13] ^ q[12] ^ q[10];  // x^16 + x^14 + x^13 + x^11 + 1

    always_ff @(posedge clk) begin
        if (rst)     q <= 16'h0001;             // 不能是 0：全 0 的下一拍还是全 0
        else if (en) q <= {q[14:0], fb};
    end
endmodule
