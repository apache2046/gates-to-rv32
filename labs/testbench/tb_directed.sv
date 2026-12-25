// 定向测试：12 个事先想好的步骤，每一步的期望都是手工算好写进去的。FIFO 深度为 4
//   make directed                      只看对错
//   make directed PLUS=+cov            再打印这 12 步碰到了哪些情形
//   make directed PLUS=+more           多走 3 步，补上变异测试指出的一个洞
`timescale 1ns/1ps
module tb_directed;
    localparam int DEPTH = 4;

    logic       clk = 1'b0;
    logic       rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    fifo     #(.WIDTH(8), .DEPTH(DEPTH)) dut (.*);
    fifo_cov #(.DEPTH(DEPTH))            cov (.*);          // 只数数，不影响电路

    always #5 clk = ~clk;

    int steps = 0;

    // 一步是一个周期：下降沿给输入，等组合逻辑稳定，看这个周期的三样输出对不对
    task automatic step(input logic push, input logic [7:0] d, input logic pop,
                        input logic want_ready, input logic want_valid, input logic [7:0] want_data);
        in_valid = push; in_data = d; out_ready = pop;
        steps++;
        #1;
        if (in_ready !== want_ready)
            fail($sformatf("in_ready 是 %b，应当是 %b", in_ready, want_ready));
        if (out_valid !== want_valid)
            fail($sformatf("out_valid 是 %b，应当是 %b", out_valid, want_valid));
        if (want_valid && out_data !== want_data)
            fail($sformatf("out_data 是 %h，应当是 %h", out_data, want_data));
        @(negedge clk);
    endtask

    task automatic fail(input string why);
        $display("FAIL  directed：%0d ns，%s", $time, why);
        $fatal(1);
    endtask

    initial begin
        rst = 1'b1; in_valid = 1'b0; in_data = 8'h00; out_ready = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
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
        if ($test$plusargs("more") != 0) begin                       // 读空之后有没有毛病，再走几步才看得见
            step(1, 8'hA7, 0,         1,       0,        8'h00);
            step(0, 8'h00, 1,         1,       1,        8'hA7);
            step(0, 8'h00, 0,         1,       0,        8'h00);
        end
        if ($test$plusargs("cov") != 0) cov.report();
        $display("PASS  directed：%0d 个步骤都和期望一致", steps);
        $finish(0);
    end
endmodule
