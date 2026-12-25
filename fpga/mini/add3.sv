// 第三个电路：三位加法器，纯组合逻辑，一只触发器都不用。
module add3 (
    input  logic       clk,
    input  logic [7:0] in,
    output logic [7:0] out
);
    assign out = {4'd0, {1'b0, in[2:0]} + {1'b0, in[5:3]}};

    logic unused;
    assign unused = &{1'b0, clk, in[7:6]};
endmodule
