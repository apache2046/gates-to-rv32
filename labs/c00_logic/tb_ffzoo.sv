`timescale 1ns/1ps
module tb_ffzoo;
    logic clk = 0, rst = 1, en = 0, d = 0;
    wire  arst = rst;
    logic q_d, q_en, q_srst, q_arst, q_t, q_jk, q_latch;
    int   errors = 0, checks = 0, async_seen = 0;

    ffzoo dut (.*);

    always #5 clk = ~clk;                       // 上升沿在 5、15、25 … ns

    // 每个上升沿记下“沿之前”的输入和输出；下降沿时按各自的规则检查新的输出
    logic pd, pen, prst, p_en, p_t, p_jk;
    always @(posedge clk) begin
        pd = d; pen = en; prst = rst;
        p_en = q_en; p_t = q_t; p_jk = q_jk;
    end

    task automatic chk(input string name, input logic got, input logic want);
        checks++;
        if (got !== want) begin
            $display("FAIL t=%0t %s：%b，应为 %b", $time, name, got, want);
            errors++;
        end
    endtask

    always @(negedge clk) if ($time > 30) begin
        chk("ff_d",    q_d,    pd);
        chk("ff_en",   q_en,   pen ? pd : p_en);
        chk("ff_srst", q_srst, prst ? 1'b0 : pd);
        chk("ff_arst", q_arst, (rst || prst) ? 1'b0 : pd);          // 异步：rst 现在是 1 就已经清零了
        chk("ff_t",    q_t,    prst ? 1'b0 : (pd ? ~p_t : p_t));
        chk("ff_jk",   q_jk,   prst ? 1'b0 : ({pd, pen} == 2'b01) ? 1'b0 : ({pd, pen} == 2'b10) ? 1'b1
                                           : ({pd, pen} == 2'b11) ? ~p_jk : p_jk);
        chk("latch_d", q_latch, pd);                                // clk 刚变 0：锁存器留住的是 clk 为 1 时最后的 d
        if (rst && !prst && q_arst === 1'b0 && q_srst === 1'b1) async_seen++;
    end

    // 输入只在下降沿之后 1 ns 变，离上升沿远远的
    logic [0:19] dv = 20'b1011_1010_0110_1101_0010;
    logic [0:19] ev = 20'b0110_1101_0011_1011_0101;
    initial begin
        $dumpfile("build/ffzoo.vcd");
        $dumpvars(0, tb_ffzoo);
        #12 rst = 0;
        for (int i = 0; i < 20; i++) begin
            @(negedge clk); #1;
            d = dv[i]; en = ev[i];
        end
        @(negedge clk); #1;
        if (errors != 0) $fatal(1, "ffzoo：%0d 处不符", errors);
        if (async_seen == 0) $fatal(1, "ffzoo：没有观察到异步复位和同步复位的差别");
        $display("PASS  ffzoo：7 种元件各自按规则更新，共 %0d 项检查；rst 在两个沿之间拉高时，异步复位的那个立刻清零，同步复位的等到了下一个沿", checks);
        $finish;
    end

    // 复位在 67 ns 拉高（两个上升沿 65 ns 和 75 ns 之间），78 ns 松开
    initial begin
        #67 rst = 1;
        #11 rst = 0;
    end
endmodule
