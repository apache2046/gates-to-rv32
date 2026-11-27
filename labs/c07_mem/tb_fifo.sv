`timescale 1ns/1ps
module tb_fifo;
    logic       clk = 1'b0;
    logic       rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    fifo #(.WIDTH(8), .DEPTH(4)) dut (.*);

    always #5 clk = ~clk;

    // 走一拍：下降沿给两端的握手输入，上升沿之前检查这一拍是否如预期
    task automatic step(input logic push, input logic [7:0] d, input logic pop,
                        input logic want_in_ready, input logic want_out_valid, input logic [7:0] want_data);
        @(negedge clk);
        in_valid = push; in_data = d; out_ready = pop;
        #1;
        if (in_ready !== want_in_ready)   $fatal(1, "%0t：in_ready=%b，期望 %b", $time, in_ready, want_in_ready);
        if (out_valid !== want_out_valid) $fatal(1, "%0t：out_valid=%b，期望 %b", $time, out_valid, want_out_valid);
        if (want_out_valid && out_data !== want_data) $fatal(1, "%0t：out_data=%h，期望 %h", $time, out_data, want_data);
    endtask

    initial begin
        $dumpfile("build/fifo.vcd");
        $dumpvars(0, tb_fifo);
        rst = 1'b1; in_valid = 1'b0; in_data = 8'h00; out_ready = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        //   写？ 数据   读？   期望：in_ready out_valid 队首
        step(1, 8'hA1, 0,           1,       0,        8'h00);    // 空队列，写入 A1
        step(1, 8'hA2, 0,           1,       1,        8'hA1);
        step(1, 8'hA3, 0,           1,       1,        8'hA1);
        step(1, 8'hA4, 0,           1,       1,        8'hA1);    // 第 4 个：写完就满了
        step(1, 8'hEE, 0,           0,       1,        8'hA1);    // 满：in_ready=0，EE 没有被接收
        step(0, 8'h00, 1,           0,       1,        8'hA1);    // 取走 A1
        step(0, 8'h00, 1,           1,       1,        8'hA2);    // 取走 A2
        step(1, 8'hB1, 1,           1,       1,        8'hA3);    // 同一拍：写 B1、取 A3
        step(1, 8'hB2, 0,           1,       1,        8'hA4);    // 写指针绕回开头
        step(0, 8'h00, 1,           1,       1,        8'hA4);
        step(0, 8'h00, 1,           1,       1,        8'hB1);
        step(0, 8'h00, 1,           1,       1,        8'hB2);    // 取走最后一个
        step(0, 8'h00, 1,           1,       0,        8'h00);    // 空：out_valid=0
        @(negedge clk) out_ready = 1'b0;
        $display("PASS  fifo：定向用例");
        $finish;
    end
endmodule
