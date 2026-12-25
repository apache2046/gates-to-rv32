// 测试台零件：下游。应当依次收到 START、START+1、START+2 …… 少一个、多一个、次序不对都会报告
//   pct    每个周期有百分之几的机会给 ready
//   shy    为 1 时，先看见 valid 才考虑给 ready。规矩允许这样做，专门用来逼出“上游在等 ready”的设计
`timescale 1ns/1ps
module rand_sink #(
    parameter int WIDTH = 8,
    parameter int START = 0
) (
    input  logic             clk,
    input  logic             rst,
    input  int               pct,
    input  logic             shy,
    input  logic             valid,
    output logic             ready,
    input  logic [WIDTH-1:0] data,
    output int               got,           // 收到几个
    output int               errors
);
    always @(negedge clk) ready <= !rst && (int'($urandom % 100) < pct) && (!shy || valid === 1'b1);

    always @(posedge clk) begin
        if (rst) begin
            got    <= 0;
            errors <= 0;
        end else if (valid && ready) begin
            got <= got + 1;
            if (data !== WIDTH'(START + got)) begin
                errors <= errors + 1;
                if (errors < 3) $display("FAIL  %0t ps：第 %0d 个数应当是 %h，收到的是 %h", $time, got + 1, WIDTH'(START + got), data);
            end
        end
    end
endmodule
