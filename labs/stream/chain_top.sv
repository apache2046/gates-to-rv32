// 只用来量频率：N 级缓冲，出口再接一个 regslice，让 ready 从触发器出发、一路传回第一级
module chain_top #(
    parameter int N     = 8,
    parameter int WIDTH = 8,
    parameter bit SLICE = 1'b0
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data
);
    logic             v, r;
    logic [WIDTH-1:0] d;

    chain #(.N(N), .WIDTH(WIDTH), .SLICE(SLICE)) u_chain (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_data(in_data), .out_valid(v), .out_ready(r), .out_data(d)
    );
    regslice #(.WIDTH(WIDTH)) u_end (
        .clk(clk), .rst(rst), .in_valid(v), .in_ready(r), .in_data(d), .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data)
    );
endmodule
