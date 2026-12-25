// 补上三样：en 有时是 0，看 wrap，数到一半再复位一次
module tb;
    logic       clk = 1'b0, rst = 1'b1, en = 1'b1, wrap;
    logic [3:0] cnt;
    int         want = 0;
    always #5 clk = ~clk;
    counter dut (.*);
    initial begin
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 60; i++) begin
            en  = (i % 3 != 1);
            rst = (i == 33);
            #1 if (cnt !== 4'(want) || wrap !== (en && want == 9)) $fatal(1, "第 %0d 个周期", i);
            want = rst ? 0 : en ? (want + 1) % 10 : want;
            @(negedge clk);
        end
        $finish;
    end
endmodule
