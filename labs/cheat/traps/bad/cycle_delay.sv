// 工具：Verilator
// 现象：算错
// 说明：用 `##n` 等时钟：等到了那个沿，`clocking` 块里采样的值却还是旧的
// 改法：`repeat (n) @(cb);`
module t;
    logic clk = 1'b0;
    int   q = 0;
    always #5 clk = ~clk;
    always @(posedge clk) q <= q + 1;
    default clocking cb @(posedge clk);
        input q;
    endclocking
    initial begin
        ##3;
        if (cb.q == 2) $display("PASS"); else $display("FAIL");
        $finish;
    end
endmodule
