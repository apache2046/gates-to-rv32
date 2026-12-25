// kiosk 的测试台：投币，然后只看串口线上说了什么
//   make sim-kiosk                 顾客投得慢，每一瓶都报出来
//   make sim-kiosk PLUS=+rush      投得飞快，话说不过来
`timescale 1ns/1ps
module tb_kiosk;
    localparam int CPB    = 4;
    localparam int BIT_NS = CPB * 10;

    logic  clk = 1'b0;
    logic  rst, coin5, coin10, tx, missed;
    string heard = "", want = "";
    int    sold = 0, lost = 0, gap;

    kiosk #(.CLKS_PER_BIT(CPB)) dut (.clk, .rst, .coin5, .coin10, .tx, .missed);

    always #5 clk = ~clk;

    // 记下应当说什么：每卖出一瓶一句，来不及说的不算
    always @(posedge clk) begin
        if (dut.vend) begin
            sold++;
            if (missed)          lost++;
            else if (dut.change) want = {want, "OK+5 "};
            else                 want = {want, "OK "};
        end
    end

    // 串口终端：一直听着 tx；换行在这里显示成空格
    initial forever begin
        logic [7:0] b;
        @(negedge tx) #(BIT_NS / 2);
        for (int i = 0; i < 8; i++) #(BIT_NS) b[i] = tx;
        if (b == "\n") heard = {heard, " "};
        else           heard = {heard, string'(b)};
        #(BIT_NS / 2 + 1);
    end

    task automatic put(input int c);
        @(negedge clk);
        coin5 = (c == 5); coin10 = (c == 10);
        @(negedge clk);
        coin5 = 1'b0; coin10 = 1'b0;
        repeat (gap) @(negedge clk);
    endtask

    initial begin
        $dumpfile("build/kiosk.vcd");
        $dumpvars(0, tb_kiosk);
        gap = $test$plusargs("rush") ? 8 : 150;         // 两枚硬币隔多少个周期
        rst = 1'b1; coin5 = 1'b0; coin10 = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        put(10); put(5);                                // 刚好
        put(10); put(10);                               // 找 5 角
        put(5);  put(5);  put(5);                       // 刚好
        put(10); put(10);                               // 找 5 角
        repeat (400) @(posedge clk);
        $display("卖出 %0d 瓶，没来得及报的 %0d 瓶，串口里听到：%s", sold, lost, heard);
        if (heard != want || sold != 4) begin
            $display("FAIL  kiosk：应当卖出 4 瓶，听到：%s", want);
            $fatal(1);
        end
        $display("PASS  kiosk：报出来的每一句都对");
        $finish;
    end
endmodule
