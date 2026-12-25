// 要放进小 FPGA 的第一个电路：四位计数器，能停，能倒着数。
module cnt4 (
    input  logic       clk,
    input  logic [7:0] in,                      // in[0] 复位，in[1] 使能，in[2] 倒数
    output logic [7:0] out                      // out[3:0] 计数值，out[7] 数到 15
);
    logic [3:0] q;
    always_ff @(posedge clk)
        if (in[0])      q <= 4'd0;
        else if (in[1]) q <= in[2] ? q - 4'd1 : q + 4'd1;
    assign out = {q == 4'd15, 3'd0, q};

    logic unused;
    assign unused = &{1'b0, in[7:3]};
endmodule
