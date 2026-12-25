// 工具：Verilator
// 现象：算错
// 说明：编译时没有加 `--coverage-user`：`cover property` 整条被丢掉，后面的动作一次也不执行。覆盖组的百分比不受影响，只是不写出 `.dat`
// 改法：加上这个开关
// 开关：--coverage-user
module t;
    logic clk = 1'b0;
    int   x = 0, hits = 0;
    always #5 clk = ~clk;
    always @(posedge clk) x <= x + 1;
    cover property (@(posedge clk) x == 5) hits++;
    initial begin
        repeat (10) @(posedge clk);
        #1 if (hits == 1) $display("PASS"); else $display("FAIL");
        $finish;
    end
endmodule
