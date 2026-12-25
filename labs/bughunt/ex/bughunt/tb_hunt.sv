// 你的测试台。裁判拿它去测 14 个版本的 ptimer：正确的要放行，有错的要报错。
// 写法随你，下面的工具可以改、可以不用。规矩只有三条：
//   1. 模块名和文件名相同（tb_hunt），被测的设计叫 ptimer
//   2. 全部检查通过，就打印 PASS 并 $finish；发现不对，就打印 FAIL 并 $fatal(1)
//   3. 只看端口，不看 dut 里面的信号
`timescale 1ns/1ps
module tb_hunt;
    logic        clk = 1'b0, rst = 1'b0, we = 1'b0, cap = 1'b0;
    logic [2:0]  addr = 3'd0;
    logic [15:0] wdata = 16'd0, rdata;
    logic        pwm, irq;

    ptimer dut (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                .rdata(rdata), .cap(cap), .pwm(pwm), .irq(irq));
    always #5 clk = ~clk;

    localparam logic [2:0] CTRL = 3'd0, PRESC = 3'd1, PERIOD = 3'd2, CMP = 3'd3,
                           COUNT = 3'd4, CAPT = 3'd5, FLAG = 3'd6;

    // 约定：每个任务都从时钟下降沿之后开始，到下降沿之后结束。这样任务可以首尾相接，周期数一个不差

    // 写一个寄存器，用掉一个周期
    task automatic wr(input logic [2:0] a, input logic [15:0] d);
        we = 1'b1; addr = a; wdata = d;
        @(negedge clk);
        we = 1'b0;
    endtask

    // 看一个寄存器，不用时钟沿（读是组合的），所以一个周期里可以看好几个。
    // 每看一次用掉 0.1 ns。下降沿到上升沿只有 5 ns：连看 50 次就跨过去了，接着的写入会丢
    task automatic see(input logic [2:0] a, input logic [15:0] want, input string what);
        addr = a;
        #0.1;
        if (rdata !== want) begin
            $display("FAIL  hunt：%0t ns，%s：读出 %h，应当是 %h", $time, what, rdata, want);
            $fatal(1);
        end
    endtask

    task automatic restart;
        rst = 1'b1;
        @(negedge clk);
        rst = 1'b0;
    endtask

    // 看门狗：设计卡死了，测试台也要能结束。要跑得更久就把时间改大
    initial begin
        #10_000_000;
        $display("FAIL  hunt：等得太久了");
        $fatal(1);
    end

    initial begin
        $timeformat(-9, 1, "", 0);
        if ($test$plusargs("wave")) begin
            $dumpfile("wave.vcd");
            $dumpvars(0, tb_hunt);
        end
        @(negedge clk);

        // S1 复位值。这是一个例子，S1 的后半句还没有查
        restart();
        see(CTRL,   16'h0000, "S1 复位后的 CTRL");
        see(PRESC,  16'h0000, "S1 复位后的 PRESC");
        see(PERIOD, 16'hFFFF, "S1 复位后的 PERIOD");
        see(CMP,    16'h0000, "S1 复位后的 CMP");
        see(COUNT,  16'h0000, "S1 复位后的 COUNT");
        see(CAPT,   16'h0000, "S1 复位后的 CAPT");
        see(FLAG,   16'h0000, "S1 复位后的 FLAG");

        // 从这里接着写：S2、S3、……、S16，再加上它们撞在一起的情形

        $display("PASS  hunt");
        $finish;
    end
endmodule
