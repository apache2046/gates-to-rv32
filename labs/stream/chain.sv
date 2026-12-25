// N 级缓冲首尾相接。SLICE = 0：每级是 hsreg，ready 一路组合地传回来；SLICE = 1：每级是两格的 regslice
module chain #(
    parameter int N     = 3,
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
    logic             v [N+1];              // v[i]、r[i]、d[i]：第 i 级前面的那组线
    logic             r [N+1];
    logic [WIDTH-1:0] d [N+1];

    assign v[0]      = in_valid;
    assign d[0]      = in_data;
    assign in_ready  = r[0];
    assign out_valid = v[N];
    assign out_data  = d[N];
    assign r[N]      = out_ready;

    for (genvar i = 0; i < N; i++) begin : g_stage
        if (SLICE) begin : g_slice
            regslice #(.WIDTH(WIDTH)) u (.clk(clk), .rst(rst), .in_valid(v[i]), .in_ready(r[i]), .in_data(d[i]),
                                         .out_valid(v[i+1]), .out_ready(r[i+1]), .out_data(d[i+1]));
        end else begin : g_reg
            hsreg    #(.WIDTH(WIDTH)) u (.clk(clk), .rst(rst), .in_valid(v[i]), .in_ready(r[i]), .in_data(d[i]),
                                         .out_valid(v[i+1]), .out_ready(r[i+1]), .out_data(d[i+1]));
        end
    end
endmodule
