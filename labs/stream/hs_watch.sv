// 握手监视器：只看三根线，盯着上游守不守规矩，再看有没有卡死
//   撤回    上个周期 valid = 1、ready = 0，这个周期 valid 却放下了
//   改数    上个周期没有被收下，这个周期 data 变了
//   卡住    valid 举了 LIMIT 个周期都没有被收下
`timescale 1ns/1ps
module hs_watch #(
    parameter     NAME  = "",
    parameter int WIDTH = 8,
    parameter int LIMIT = 1000
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             valid,
    input  logic             ready,
    input  logic [WIDTH-1:0] data,
    output int               errors
);
    logic             waiting;              // 上个周期有数据，没被收下
    logic [WIDTH-1:0] held;                 // 当时的数据
    int               waited;

    always @(posedge clk) begin
        if (rst) begin
            waiting <= 1'b0;
            waited  <= 0;
            errors  <= 0;
        end else begin
            waiting <= valid && !ready;
            held    <= data;
            waited  <= (valid && !ready) ? waited + 1 : 0;
            if (waiting && !valid) begin
                errors <= errors + 1;
                if (errors < 3) $display("FAIL  %0t ps：%s：%h 还没有被收下，valid 就撤回了", $time, NAME, held);
            end else if (waiting && data !== held) begin
                errors <= errors + 1;
                if (errors < 3) $display("FAIL  %0t ps：%s：%h 还没有被收下，data 就变成了 %h", $time, NAME, held, data);
            end
            if (waited == LIMIT) begin
                errors <= errors + 1;
                $display("FAIL  %0t ps：%s：卡住了，valid 等了 %0d 个周期没人收", $time, NAME, LIMIT);
            end
        end
    end
endmodule
