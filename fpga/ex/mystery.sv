// 读懂 mystery_net.v，用你自己的话把同一个电路写出来：不许抄真值表，三五行就够。
module mystery (
    input  logic       clk,
    input  logic       rst,
    output logic [3:0] q
);
    // 你的代码写在这里
    always_ff @(posedge clk) q <= 4'd0;

    logic unused;
    assign unused = rst;
endmodule
