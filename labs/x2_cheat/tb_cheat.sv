// 附录 A1 的测试台：这里的写法只给仿真器看，不会变成电路。
`timescale 1ns/1ps
module tb_cheat;
    // ── 时钟：每 5 ns 翻转一次，周期 10 ns ──
    logic clk = 1'b0;
    always #5 clk = ~clk;

    // ── 被测电路和接它的信号 ──
    logic       rst, en, wrap;
    logic [3:0] cnt;
    ch_counter #(.MAX(9)) dut (.clk(clk), .rst(rst), .en(en), .cnt(cnt), .wrap(wrap));

    logic [7:0] a, b, big;
    ch_function u_max (.a(a), .b(b), .big(big));

    // ── 任务：把一串重复的动作起个名字 ──
    int errors = 0;
    task automatic expect_cnt(input logic [3:0] want);
        if (cnt !== want) begin                         // !== 连 x、z 也比较；测试台里用它，不用 !=
            $display("FAIL t=%0t：cnt = %0d，应为 %0d", $time, cnt, want);
            errors++;
        end
    endtask

    initial begin
        if ($test$plusargs("vcd")) begin              // 命令行带 +vcd 才写波形
            $dumpfile("build/tb_cheat.vcd");
            $dumpvars(0, tb_cheat);
        end

        // 复位两拍
        rst = 1'b1; en = 1'b0; a = '0; b = '0;
        repeat (2) @(posedge clk);
        #1 rst = 1'b0;                                  // 在时钟沿之后一点点改输入，避开竞争
        expect_cnt(4'd0);

        // 数 12 拍：0 … 9 之后回到 0
        en = 1'b1;
        for (int i = 1; i <= 12; i++) begin
            @(posedge clk); #1;
            expect_cnt(4'(i % 10));
        end

        // 随机测试：和一行“参考答案”比较
        for (int i = 0; i < 200; i++) begin
            a = 8'($urandom_range(0, 255));
            b = 8'($urandom_range(0, 255));
            #1;
            if (big !== (a > b ? a : b)) begin
                $display("FAIL max2(%0d, %0d) = %0d", a, b, big);
                errors++;
            end
        end

        if (errors != 0) $fatal(1, "%0d 处不符", errors);   // $fatal：打印并以非零状态退出
        $display("PASS  ch_counter 数了 12 拍；ch_function 随机 200 组");
        $finish;
    end
endmodule
