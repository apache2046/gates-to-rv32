// 权重固定的阵列里的一个单元：权重 held 装好以后就不动；输入 x 往右走，和 sum 往下走，每过一格多加一项
module ws_pe (
    input  logic        clk,
    input  logic        load,              // 1：收下上面来的权重，手里原来的那个交给下面
    input  logic [7:0]  w_in,
    output logic [7:0]  held,
    input  logic [7:0]  x_in,
    output logic [7:0]  x_out,
    input  logic [31:0] sum_in,
    output logic [31:0] sum_out
);
    logic signed [15:0] prod;
    assign prod = $signed(held) * $signed(x_in);

    always_ff @(posedge clk) begin
        if (load) held <= w_in;
        x_out   <= x_in;
        sum_out <= sum_in + {{16{prod[15]}}, prod};
    end
endmodule
