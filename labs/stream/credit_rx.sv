// credit 流控的接收端：有多少个名额，就要有多少格位置。取走一个，还一个名额
module credit_rx #(
    parameter int WIDTH   = 8,
    parameter int CREDITS = 8
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             rx_valid,
    input  logic [WIDTH-1:0] rx_data,
    output logic             credit,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data
);
    fifo_cnt #(.WIDTH(WIDTH), .DEPTH(CREDITS)) u_fifo (
        .clk(clk), .rst(rst), .in_valid(rx_valid), .in_ready(), .in_data(rx_data),      // 不用看 in_ready：不会满
        .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data), .count()
    );

    always_ff @(posedge clk) credit <= !rst && out_valid && out_ready;
endmodule
