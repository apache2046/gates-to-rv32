// 近满标志：留出 LAT 格，给已经在路上的数
module afull #(
    parameter int DEPTH = 16,
    parameter int LAT   = 3
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic [7:0] in_data,
    output logic       stop,
    output logic       out_valid,
    input  logic       out_ready,
    output logic [7:0] out_data
);
    logic [$clog2(DEPTH+1)-1:0] count;

    fifo_cnt #(.WIDTH(8), .DEPTH(DEPTH)) u_fifo (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(), .in_data(in_data),
        .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data), .count(count)
    );

    // 喊停之后最多还会来 LAT 个，所以剩下 LAT 格的时候就要喊
    assign stop = (int'(count) >= DEPTH - LAT);
endmodule
