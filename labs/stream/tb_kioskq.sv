// 同一位顾客，三台售货机：不排队的（../fsm/kiosk.sv）、能排 2 句的、能排 4 句的。
//   make sim-kioskq    投得飞快，看各自丢了几句，串口里听到什么
`timescale 1ns/1ps

// 串口终端：一直听着 tx，听到的字接成一串；换行显示成空格
module tty #(
    parameter int BIT_NS = 40
) (
    input logic tx
);
    string heard = "";
    initial forever begin
        logic [7:0] b;
        @(negedge tx) #(BIT_NS / 2);
        for (int i = 0; i < 8; i++) #(BIT_NS) b[i] = tx;
        if (b == "\n") heard = {heard, " "};
        else           heard = {heard, string'(b)};
        #(BIT_NS / 2 + 1);
    end
endmodule

module tb_kioskq;
    localparam int CPB = 4;

    logic       clk = 1'b0;
    logic       rst, coin5, coin10;
    logic [2:0] tx, missed;
    string      want [3];                   // 没有丢的那几句，按次序接起来
    int         lost [3];
    int         sold, first, last;          // 卖出几瓶；第一瓶和最后一瓶在第几个周期
    int         now = 0;

    kiosk  #(.CLKS_PER_BIT(CPB))             k0 (.clk, .rst, .coin5, .coin10, .tx(tx[0]), .missed(missed[0]));
    kioskq #(.CLKS_PER_BIT(CPB), .DEPTH(2)) k2 (.clk, .rst, .coin5, .coin10, .tx(tx[1]), .missed(missed[1]));
    kioskq #(.CLKS_PER_BIT(CPB), .DEPTH(4)) k4 (.clk, .rst, .coin5, .coin10, .tx(tx[2]), .missed(missed[2]));

    tty #(.BIT_NS(CPB * 10)) t0 (.tx(tx[0]));
    tty #(.BIT_NS(CPB * 10)) t2 (.tx(tx[1]));
    tty #(.BIT_NS(CPB * 10)) t4 (.tx(tx[2]));

    always #5 clk = ~clk;

    always @(posedge clk) begin
        now <= now + 1;
        if (!rst && k0.vend) begin          // 三台投的币一样，卖出的时刻也一样
            sold = sold + 1;
            if (sold == 1) first = now;
            last = now;
            for (int i = 0; i < 3; i++) begin
                if (missed[i])      lost[i] = lost[i] + 1;
                else if (k0.change) want[i] = {want[i], "OK+5 "};
                else                want[i] = {want[i], "OK "};
            end
        end
    end

    task automatic put(input int c);
        @(negedge clk);
        coin5 = (c == 5); coin10 = (c == 10);
        @(negedge clk);
        coin5 = 1'b0; coin10 = 1'b0;
        repeat (8) @(negedge clk);
    endtask

    initial begin
        $dumpfile("build/kioskq.vcd");
        $dumpvars(0, tb_kioskq);
        sold = 0; first = 0; last = 0;
        for (int i = 0; i < 3; i++) begin
            want[i] = "";
            lost[i] = 0;
        end
        rst = 1'b1; coin5 = 1'b0; coin10 = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        put(10); put(5);                    // 刚好
        put(10); put(10);                   // 找 5 角
        put(5);  put(5);  put(5);           // 刚好
        put(10); put(10);                   // 找 5 角
        repeat (900) @(posedge clk);        // 4 句最多 16 个字节，每个 40 个周期

        $display("%0d 个周期里卖出 %0d 瓶", last - first, sold);
        $display("  不排队   丢了 %0d 句，听到 %s", lost[0], t0.heard);
        $display("  排 2 句  丢了 %0d 句，听到 %s", lost[1], t2.heard);
        $display("  排 4 句  丢了 %0d 句，听到 %s", lost[2], t4.heard);
        if (t0.heard != want[0] || t2.heard != want[1] || t4.heard != want[2])
            $fatal(1, "kioskq：听到的和应当报的不一样，应当是 %s/ %s/ %s", want[0], want[1], want[2]);
        if (sold != 4 || lost[2] != 0) $fatal(1, "kioskq：排 4 句的那一台应当一句不丢");
        $display("PASS  kioskq：没有丢的每一句都报对了");
        $finish;
    end
endmodule
