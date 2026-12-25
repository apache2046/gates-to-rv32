// 练习 mutscore：令牌桶 bucket.sv 的测试台。它现在能跑，也能抓住一些错，但是很松。
// 裁判把 bucket.sv 自动改坏八十多处，看这个测试台抓得住几处，去掉改了也看不出来的，得分要到 95 %。
//   make ex-mutscore
`timescale 1ns/1ps
module tb_bucket;
    logic       clk = 1'b0;
    logic       rst = 1'b1, req = 1'b0, grant;
    logic [2:0] level;

    bucket #(.MAX(4), .PERIOD(5)) dut (.*);

    always #5 clk = ~clk;

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        // 桶是满的，连着要 4 次都该批；第 5 次还没有补上，不该批
        req = 1'b1;
        for (int i = 0; i < 4; i++) begin
            #1;
            if (!grant) begin
                $display("FAIL  bucket：第 %0d 次应当批", i + 1);
                $fatal(1);
            end
            @(negedge clk);
        end
        #1;
        if (grant) begin
            $display("FAIL  bucket：桶空了还在批");
            $fatal(1);
        end
        $display("PASS  bucket");
        $finish(0);
    end
endmodule
