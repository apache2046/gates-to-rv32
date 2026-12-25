module tb_nthtrig;
    logic        clk = 1'b0, rst = 1'b1, arm = 1'b0, match = 1'b0, fire;
    logic [15:0] n = 16'd1;
    int          seen, want, fired = 0;
    logic        armed = 1'b0, was = 1'b0, expect_fire;
    nthtrig dut (.*);
    always #5 clk = ~clk;
    initial begin
        repeat (3) @(negedge clk);
        rst = 1'b0;
        seen = 0; want = 1;
        for (int i = 0; i < 40000; i++) begin
            arm   = ($urandom_range(90) == 0);
            n     = 16'($urandom_range(7));
            match = ($urandom_range(2) == 0) ? !match : match;
            // 参考模型：照题目的话直接数
            expect_fire = 1'b0;
            if (arm) begin
                armed = 1'b1;
                seen  = 0;
                want  = (n == 0) ? 1 : int'(n);
            end
            if (match && (arm || !was)) seen++;
            if (armed && match && (arm || !was) && seen == want) begin
                expect_fire = 1'b1;
                armed       = 1'b0;
            end
            was = match;
            @(negedge clk);
            if (fire !== expect_fire) begin
                $display("FAIL  第 %0d 个周期：要的是第 %0d 次，现在是第 %0d 次，fire 应当是 %b，得到 %b", i, want, seen, expect_fire, fire);
                $fatal(1);
            end
            fired += int'(fire);
        end
        // 最后考一次很大的 n：计数器够不够宽
        @(negedge clk) begin arm = 1'b1; n = 16'd40000; match = 1'b1; end
        for (int k = 1; k <= 40000; k++) begin
            @(negedge clk) arm = 1'b0;
            if (fire !== (k == 40000)) begin
                $display("FAIL  要的是第 40000 次，现在是第 %0d 次，fire 应当是 %b，得到 %b", k, k == 40000, fire);
                $fatal(1);
            end
            match = 1'b0;
            @(negedge clk) match = 1'b1;
        end
        if (fired < 100) $display("FAIL  只触发了 %0d 次，没有考到", fired);
        else             $display("PASS  四万个周期，触发 %0d 次，次次都在该在的地方", fired);
        $finish;
    end
endmodule
