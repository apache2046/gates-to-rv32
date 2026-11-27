// 练习 7.2（挑战）：握手寄存器。在一条 valid / ready 通路中间插一级寄存器：
// 数据晚一拍到达下游，但一个都不能丢、不能重、不能乱序，而且两头都畅通时每拍仍能传一个。
//
// 寄存器里要么空着（out_valid = 0），要么存着一个还没被取走的数据（out_valid = 1）。
// 什么时候可以接收上游的新数据？现在的写法是“永远可以”，下游一堵就会丢数据。
module hsreg #(
    parameter int WIDTH = 8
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
    assign in_ready = 1'b1;                 // TODO

    always_ff @(posedge clk) begin
        if (rst) begin
            out_valid <= 1'b0;
        end else if (in_ready) begin
            out_valid <= in_valid;
            if (in_valid) out_data <= in_data;
        end
    end
endmodule
