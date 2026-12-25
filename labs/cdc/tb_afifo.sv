// 异步 FIFO 的测试台：激励和检查都在 cross_bench.sv 里。深度用 make sim-afifo DEPTH=16 换。
`timescale 1ns/1ps
module tb_afifo #(
    parameter int DEPTH = 8
);
    localparam int WIDTH = 8;
    localparam int CW    = $clog2(DEPTH) + 1;

    logic             wclk, wrst, in_valid, in_ready, rclk, rrst, out_valid, out_ready;
    logic [WIDTH-1:0] in_data, out_data;
    logic [CW-1:0]    out_count;

    afifo       #(.WIDTH(WIDTH), .DEPTH(DEPTH))              dut   (.*);
    cross_bench #(.WIDTH(WIDTH), .CW(CW), .NAME("afifo"))    bench (.*);

    initial begin
        $dumpfile("build/afifo.vcd");
        $dumpvars(0, tb_afifo);
        #3000 $dumpoff;
    end
endmodule
