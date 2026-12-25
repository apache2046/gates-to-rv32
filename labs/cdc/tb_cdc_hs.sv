// 握手过桥的测试台：激励和检查都在 cross_bench.sv 里，和异步 FIFO 用的是同一份。
`timescale 1ns/1ps
module tb_cdc_hs;
    localparam int WIDTH = 8;

    logic             wclk, wrst, in_valid, in_ready, rclk, rrst, out_valid, out_ready;
    logic [WIDTH-1:0] in_data, out_data;
    logic [0:0]       out_count;

    cdc_hs #(.W(WIDTH)) dut (.clk_a(wclk), .rst_a(wrst), .a_valid(in_valid), .a_ready(in_ready), .a_data(in_data),
                             .clk_b(rclk), .rst_b(rrst), .b_valid(out_valid), .b_ready(out_ready), .b_data(out_data));
    assign out_count = out_valid;                   // 握手过桥一次只有一个字

    cross_bench #(.WIDTH(WIDTH), .CW(1), .NAME("cdc_hs")) bench (.*);

    initial begin
        $dumpfile("build/cdc_hs.vcd");
        $dumpvars(0, tb_cdc_hs);
        #3000 $dumpoff;
    end
endmodule
