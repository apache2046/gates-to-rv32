// 一份普通的 ptimer 测试台：照着规格书，把每个功能各试一遍
`timescale 1ns/1ps
module tb_naive;
    logic        clk = 1'b0, rst = 1'b1, we = 1'b0, cap = 1'b0;
    logic [2:0]  addr = 3'd0;
    logic [15:0] wdata = 16'd0, rdata;
    logic        pwm, irq;

    ptimer dut (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                .rdata(rdata), .cap(cap), .pwm(pwm), .irq(irq));
    always #5 clk = ~clk;

    localparam logic [2:0] CTRL = 3'd0, PRESC = 3'd1, PERIOD = 3'd2, CMP = 3'd3,
                           COUNT = 3'd4, CAPT = 3'd5, FLAG = 3'd6;

    // 写一个寄存器：从一个下降沿到下一个下降沿，正好一个周期
    task automatic wr(input logic [2:0] a, input logic [15:0] d);
        we = 1'b1; addr = a; wdata = d;
        @(negedge clk);
        we = 1'b0;
    endtask

    // 读一个寄存器，和应当的值比较
    task automatic rd(input logic [2:0] a, input logic [15:0] want, input string what);
        addr = a;
        #1;
        if (rdata !== want) begin
            $display("FAIL  naive：%0t ns，%s 读出 %h，应当是 %h", $time, what, rdata, want);
            $fatal(1);
        end
    endtask

    task automatic pin(input logic got, input logic want, input string what);
        if (got !== want) begin
            $display("FAIL  naive：%0t ns，%s 是 %b，应当是 %b", $time, what, got, want);
            $fatal(1);
        end
    endtask

    // 每个测试从复位开始，互不干扰
    task automatic restart;
        rst = 1'b1;
        @(negedge clk);
        rst = 1'b0;
    endtask

    int high;

    initial begin
        $timeformat(-9, 0, "", 0);
        // 1. 复位值
        @(negedge clk);
        restart();
        rd(CTRL,   16'h0000, "复位后的 CTRL");
        rd(PRESC,  16'h0000, "复位后的 PRESC");
        rd(PERIOD, 16'hFFFF, "复位后的 PERIOD");
        rd(CMP,    16'h0000, "复位后的 CMP");
        rd(COUNT,  16'h0000, "复位后的 COUNT");
        rd(CAPT,   16'h0000, "复位后的 CAPT");
        rd(FLAG,   16'h0000, "复位后的 FLAG");
        @(negedge clk);

        // 2. 写进去，读回来
        wr(PRESC,  16'h0003); rd(PRESC,  16'h0003, "PRESC");
        wr(PERIOD, 16'h0009); rd(PERIOD, 16'h0009, "PERIOD");
        wr(CMP,    16'h0004); rd(CMP,    16'h0004, "CMP");
        @(negedge clk);

        // 3. 数到 PERIOD 就回零，标志和中断都来；写 1 清掉；再转一圈，标志又来
        restart();
        wr(PERIOD, 16'd9);
        wr(CTRL, 16'h0011);
        for (int i = 0; i < 10; i++) begin
            rd(COUNT, 16'(i), "COUNT");
            @(negedge clk);
        end
        rd(COUNT, 16'd0, "回零后的 COUNT");
        rd(FLAG, 16'h0001, "回零后的 FLAG");
        pin(irq, 1'b1, "回零后的 irq");
        wr(FLAG, 16'h0001);
        rd(FLAG, 16'h0000, "清掉以后的 FLAG");
        pin(irq, 1'b0, "清掉以后的 irq");
        repeat (9) @(negedge clk);
        rd(COUNT, 16'd0, "第二次回零后的 COUNT");
        rd(FLAG, 16'h0001, "第二次回零后的 FLAG");
        @(negedge clk);

        // 4. PWM：一圈 10 个时钟周期里，应当有 4 个是高电平
        restart();
        wr(PERIOD, 16'd9);
        wr(CMP, 16'd4);
        wr(CTRL, 16'h0001);
        high = 0;
        repeat (10) begin
            #1 if (pwm) high++;
            @(negedge clk);
        end
        if (high != 4) begin
            $display("FAIL  naive：%0t ns，PWM 一圈里高了 %0d 个周期，应当是 4 个", $time, high);
            $fatal(1);
        end

        // 5. 预分频：PRESC = 3，每 4 个周期加 1
        restart();
        wr(PRESC, 16'd3);
        wr(CTRL, 16'h0001);
        repeat (4) @(negedge clk);
        rd(COUNT, 16'd1, "4 个周期后的 COUNT");
        repeat (4) @(negedge clk);
        rd(COUNT, 16'd2, "8 个周期后的 COUNT");
        @(negedge clk);

        // 6. 单次模式：数完一圈自己停
        restart();
        wr(PERIOD, 16'd5);
        wr(CTRL, 16'h0003);
        repeat (20) @(negedge clk);
        rd(CTRL, 16'h0002, "单次结束后的 CTRL");
        rd(COUNT, 16'd0, "单次结束后的 COUNT");
        rd(FLAG, 16'h0001, "单次结束后的 FLAG");
        @(negedge clk);

        // 7. 捕获：第一次记下 COUNT；没清又来一次，CAPT 不变，LOST 置 1
        restart();
        wr(CTRL, 16'h0001);
        repeat (6) @(negedge clk);
        cap = 1'b1; @(negedge clk); cap = 1'b0;
        rd(CAPT, 16'd6, "捕获到的值");
        rd(FLAG, 16'h0002, "捕获后的 FLAG");
        repeat (3) @(negedge clk);
        cap = 1'b1; @(negedge clk); cap = 1'b0;
        rd(CAPT, 16'd6, "第二次捕获后的 CAPT");
        rd(FLAG, 16'h0006, "第二次捕获后的 FLAG");
        wr(FLAG, 16'h0006);
        rd(FLAG, 16'h0000, "清掉以后的 FLAG");

        $display("PASS  naive：七项功能都试过了");
        $finish;
    end
endmodule
