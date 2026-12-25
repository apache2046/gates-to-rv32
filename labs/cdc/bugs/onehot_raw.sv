// 和 onehot.sv 只差一处：go 没有过同步器，直接进了三位状态的逻辑
module onehot (
    input  logic       clk,
    input  logic       rst,
    input  logic       go,
    output logic [2:0] st
);
    logic       go_s;
    logic [2:0] next;

    assign go_s = go;

    assign next[0] = (st[0] && !go_s) || st[2];
    assign next[1] = (st[0] || st[1]) && go_s;
    assign next[2] = st[1] && !go_s;

    dffm #(.INIT(1'b1)) u0 (.clk(clk), .rst(rst), .d(next[0]), .q(st[0]));
    dffm #(.INIT(1'b0)) u1 (.clk(clk), .rst(rst), .d(next[1]), .q(st[1]));
    dffm #(.INIT(1'b0)) u2 (.clk(clk), .rst(rst), .d(next[2]), .q(st[2]));
endmodule
