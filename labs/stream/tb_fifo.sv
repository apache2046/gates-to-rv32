// 深度为 4 的 FIFO：先走一遍固定的步骤（写满、边写边读、读空），每一步都写明期望；另一份接到通用测试台上随机测
`timescale 1ns/1ps
module tb_fifo;
    logic       clk, rst, in_valid, in_ready, out_valid, out_ready;            // 随机的那一份
    logic [7:0] in_data, out_data;
    logic       s_rst, s_in_valid, s_in_ready, s_out_valid, s_out_ready;       // 固定步骤的那一份
    logic [7:0] s_in_data, s_out_data;

    fifo #(.WIDTH(8), .DEPTH(4)) dut_r (.*);
    hs_bench #(.NAME("fifo"), .LAT(1), .RATE(100), .CAP(4)) bench (.*);

    fifo #(.WIDTH(8), .DEPTH(4)) dut (.clk, .rst(s_rst), .in_valid(s_in_valid), .in_ready(s_in_ready), .in_data(s_in_data),
                                      .out_valid(s_out_valid), .out_ready(s_out_ready), .out_data(s_out_data));

    // 一步是一个周期：下降沿给输入，等组合逻辑稳定，看这个周期的三样输出对不对
    task automatic step(input logic push, input logic [7:0] d, input logic pop,
                        input logic want_ready, input logic want_valid, input logic [7:0] want_data);
        s_in_valid = push; s_in_data = d; s_out_ready = pop;
        #1;
        if (s_in_ready !== want_ready)                $fatal(1, "%0t ps：in_ready 是 %b，应当是 %b", $time, s_in_ready, want_ready);
        if (s_out_valid !== want_valid)               $fatal(1, "%0t ps：out_valid 是 %b，应当是 %b", $time, s_out_valid, want_valid);
        if (want_valid && s_out_data !== want_data)   $fatal(1, "%0t ps：out_data 是 %h，应当是 %h", $time, s_out_data, want_data);
        @(negedge clk);
    endtask

    initial begin
        $dumpfile("build/fifo.vcd");
        $dumpvars(0, tb_fifo);
        s_rst = 1'b1; s_in_valid = 1'b0; s_in_data = 8'h00; s_out_ready = 1'b0;
        repeat (2) @(negedge clk);
        s_rst = 1'b0;
        //   写？ 数据   读？   应当是：in_ready out_valid 队首
        step(1, 8'hA1, 0,             1,       0,        8'h00);    // 空队列，写入 A1
        step(1, 8'hA2, 0,             1,       1,        8'hA1);
        step(1, 8'hA3, 0,             1,       1,        8'hA1);
        step(1, 8'hA4, 0,             1,       1,        8'hA1);    // 第 4 个，写完就满了
        step(1, 8'hA5, 0,             0,       1,        8'hA1);    // 满：A5 没有被收下，继续举着
        step(1, 8'hA5, 1,             0,       1,        8'hA1);    // 取走 A1；这个周期还是满的
        step(1, 8'hA5, 1,             1,       1,        8'hA2);    // 同一个沿：写进 A5，取走 A2
        step(1, 8'hA6, 1,             1,       1,        8'hA3);    // 写指针绕回开头之后，照常
        step(0, 8'h00, 1,             1,       1,        8'hA4);
        step(0, 8'h00, 1,             1,       1,        8'hA5);
        step(0, 8'h00, 1,             1,       1,        8'hA6);    // 取走最后一个
        step(0, 8'h00, 1,             1,       0,        8'h00);    // 空
        s_out_ready = 1'b0;
        $display("PASS  fifo：12 个固定步骤");
    end
    initial #100000 $dumpoff;                  // 后面都是随机测试，波形不记了
endmodule
