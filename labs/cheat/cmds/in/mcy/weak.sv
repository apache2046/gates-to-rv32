// 只数数：不碰 en，也不看 wrap
module tb;
    logic       clk = 1'b0, rst = 1'b1, en = 1'b1, wrap;
    logic [3:0] cnt;
    always #5 clk = ~clk;
    counter dut (.*);
    initial begin
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 25; i++) begin
            if (cnt !== 4'(i % 10)) $fatal(1, "第 %0d 个周期", i);
            @(negedge clk);
        end
        $finish;
    end
endmodule
