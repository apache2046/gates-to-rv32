// round-robin 仲裁器：随机请求对照模型，再让四家同时要，看每家分到几次
`timescale 1ns/1ps
module tb_arb;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    logic rst = 1'b1, take = 1'b0;
    logic [3:0] req = 4'd0, gnt;
    arb_rr #(.N(4)) dut (.clk, .rst, .req, .take, .gnt);

    int errors = 0, last = 3, want, share [4], checks = 0;
    task automatic check(input string what, input int got, input int exp);
        checks++;
        if (got !== exp) begin
            errors++;
            if (errors <= 10) $display("FAIL  %0t ns  %s：得到 %0d，应当是 %0d", $time, what, got, exp);
        end
    endtask

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int t = 0; t < 4000; t++) begin
            @(negedge clk);
            req  = 4'($urandom);
            take = 1'($urandom);
            #1;
            want = -1;                                      // 模型：从上次赢家的下一家开始，转一圈找第一个
            for (int k = 1; k <= 4; k++) if (want < 0 && req[(last + k) % 4]) want = (last + k) % 4;
            check("授权", int'(gnt), want < 0 ? 0 : 1 << want);
            if (take && want >= 0) last = want;
        end
        @(negedge clk) req = 4'hF; take = 1'b1;
        for (int t = 0; t < 40; t++) begin
            #1 for (int k = 0; k < 4; k++) share[k] += int'(gnt[k]);
            @(negedge clk);
        end
        for (int k = 0; k < 4; k++) check($sformatf("四家都要时第 %0d 家分到的次数", k), share[k], 10);

        if (errors != 0) begin $display("FAIL  tb_arb：%0d 处不符", errors); $fatal(1); end
        $display("PASS  tb_arb：核对 %0d 次；四家同时要，40 拍里各得 %0d 次", checks, share[0]);
        $finish;
    end
endmodule
