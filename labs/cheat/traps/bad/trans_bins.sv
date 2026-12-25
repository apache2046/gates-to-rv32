// 工具：Verilator
// 现象：算错
// 说明：两种跳变合写成 `bins x[] = (…), (…);`，标准说是两个仓，这一版只造一个：走过其中一种，覆盖率就到了 100%
// 改法：一种跳变写一个仓
module t;
    logic       clk = 1'b0;
    logic [1:0] v = 2'd0;
    always #5 clk = ~clk;
    covergroup cg @(posedge clk);
        coverpoint v { bins x[] = (2'd1 => 2'd2), (2'd2 => 2'd1); }
    endgroup
    cg c = new;
    initial begin
        @(negedge clk) v = 2'd1;
        @(negedge clk) v = 2'd2;                    // 只走过 1 → 2
        repeat (2) @(negedge clk);
        if (c.get_inst_coverage() == 50.0) $display("PASS"); else $display("FAIL");
        $finish;
    end
endmodule
