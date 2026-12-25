// 把 brtrace.py 记下的真实分支一条一条喂给方向预测器，数它猜错几次。
//   vvp … +trace=build/coremark.br
`timescale 1ns / 1ns
module tb_dir;
    logic        clk = 1'b0, rst = 1'b1, guess, learn = 1'b0, taken = 1'b0;
    logic [31:2] pc = '0;
    always #5 clk = !clk;

    dirpred dut (.*);

    string       path;
    int          f, insns, n = 0, wrong = 0, go;
    logic [7:0]  kind;
    logic [31:0] at, to;
    initial begin
        if (!$value$plusargs("trace=%s", path)) $fatal(1, "要给 +trace=文件");
        f = $fopen(path, "r");
        if (f == 0 || $fscanf(f, "%d", insns) != 1) $fatal(1, "读不了 %s", path);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        while ($fscanf(f, " %c %h %h %d", kind, at, to, go) == 4) begin
            if (kind != "b") continue;          // 只管条件分支：别的转移一定会跳
            pc    = at[31:2];
            taken = (go != 0);
            learn = 1'b1;
            #1;                                 // 组合逻辑先算出它的猜测
            if (guess !== taken) wrong++;
            n++;
            @(negedge clk);
        end
        $display("%0d 条分支，猜错 %0d 次", n, wrong);
        $finish(0);
    end
endmodule
