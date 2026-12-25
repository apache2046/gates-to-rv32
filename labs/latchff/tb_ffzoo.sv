// ffzoo 的测试台：七只元件，每一只都按自己的规矩核对
`timescale 1ns/1ps
module tb_ffzoo;
    logic clk = 0, rst = 1, en = 0, d = 0;
    logic q_d, q_en, q_srst, q_arst, q_t, q_jk, q_latch;
    int   checks = 0, bad = 0;

    ffzoo dut (.clk(clk), .rst(rst), .arst(rst), .en(en), .d(d), .q_d(q_d), .q_en(q_en), .q_srst(q_srst),
               .q_arst(q_arst), .q_t(q_t), .q_jk(q_jk), .q_latch(q_latch));

    always #5 clk = ~clk;                       // 上升沿在 5、15、25 … ns

    // 上升沿到来的一刻，记下此时的输入和旧的输出
    logic at_d, at_en, at_rst, was_en, was_t, was_jk;
    always @(posedge clk) begin
        at_d = d; at_en = en; at_rst = rst;
        was_en = q_en; was_t = q_t; was_jk = q_jk;
    end

    task automatic chk(input string name, input logic got, input logic want);
        checks++;
        if (got !== want) begin
            if (bad < 6) $display("  第 %0d ns，%s：%b，应当是 %b", int'($realtime), name, got, want);
            bad++;
        end
    endtask

    // 下降沿时检查：新的输出应当由“沿上的输入”和“旧的输出”决定
    always @(negedge clk) if ($time > 30) begin
        chk("D",        q_d,     at_d);
        chk("带使能",   q_en,    at_en ? at_d : was_en);
        chk("同步复位", q_srst,  at_rst ? 1'b0 : at_d);
        chk("异步复位", q_arst,  (rst || at_rst) ? 1'b0 : at_d);         // rst 此刻是 1 就已经清掉了
        chk("T",        q_t,     at_rst ? 1'b0 : at_d ? ~was_t : was_t);
        chk("JK",       q_jk,    at_rst ? 1'b0 : (at_d && at_en) ? ~was_jk : at_d ? 1'b1 : at_en ? 1'b0 : was_jk);
        chk("锁存器",   q_latch, d);                                     // clk 刚变 0，留住的是此刻的 d
    end

    // d 和 en 只在下降沿之后 1 ns 变，离上升沿远远的
    localparam logic [0:19] DS = 20'b0101_0110_1011_0100_1101;
    localparam logic [0:19] ES = 20'b1100_1011_0100_1101_0110;
    initial begin
        $dumpfile("build/ffzoo.vcd");
        $dumpvars(0, tb_ffzoo);
        for (int i = 0; i < 20; i++) begin
            @(negedge clk); #1;
            d = DS[i]; en = ES[i];
        end
        @(negedge clk); #1;
        if (bad != 0) begin
            $display("FAIL  ffzoo：%0d 次检查里有 %0d 次不对", checks, bad);
            $fatal(1);
        end
        $display("PASS  ffzoo：7 只元件各按各的规矩，%0d 次检查都对", checks);
        $finish;
    end

    // 复位：一开始就有；67 ns 又来一次，正好在 65 和 75 两个上升沿之间，78 ns 松开
    initial begin
        #22 rst = 0;
        #45 rst = 1;
        #1  chk("异步复位（刚拉高 1 ns）", q_arst, 1'b0);
            chk("同步复位（刚拉高 1 ns）", q_srst, 1'b1);                // 还没有等到时钟沿，应当没动
        #10 rst = 0;
    end
endmodule
