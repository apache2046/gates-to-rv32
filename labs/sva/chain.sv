// 三个现成的模块串在一起：N 路数据先仲裁成一路，进 FIFO，再经过一级 skid buffer 出去
module chain #(
    parameter int N     = 4,
    parameter int WIDTH = 8
) (
    input  logic                    clk,
    input  logic                    rst,
    input  logic [N-1:0]            in_valid,
    output logic [N-1:0]            in_ready,
    input  logic [N-1:0][WIDTH-1:0] in_data,
    output logic                    out_valid,
    input  logic                    out_ready,
    output logic [WIDTH-1:0]        out_data
);
    logic             a_valid, a_ready, f_valid, f_ready;
    logic [WIDTH-1:0] a_data, f_data;

    arb_rr #(.N(N), .WIDTH(WIDTH)) u_arb (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_data(in_data),
        .out_valid(a_valid), .out_ready(a_ready), .out_data(a_data));

    fifo #(.WIDTH(WIDTH), .DEPTH(4)) u_fifo (
        .clk(clk), .rst(rst), .in_valid(a_valid), .in_ready(a_ready), .in_data(a_data),
        .out_valid(f_valid), .out_ready(f_ready), .out_data(f_data));

    skid #(.WIDTH(WIDTH)) u_skid (
        .clk(clk), .rst(rst), .in_valid(f_valid), .in_ready(f_ready), .in_data(f_data),
        .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data));
endmodule
