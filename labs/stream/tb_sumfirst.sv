// 等着的那一路深度从 1 到 4，各跑一份。每一份都送 200 包，看哪几份会卡死
`timescale 1ns/1ps
module tb_sumfirst;
    logic       clk = 1'b0;
    logic       rst;
    int         idle [5];
    int         sent [5];
    int         got  [5];
    int         bad = 0;

    always #5 clk = ~clk;

    for (genvar d = 1; d <= 4; d++) begin : g
        logic       in_valid, in_ready, out_valid, out_ready;
        logic [7:0] in_data, out_data, want, sum;
        int         k, n;

        rand_src #(.START(1)) src (.clk, .rst, .pct(100), .limit(800), .valid(in_valid), .ready(in_ready), .data(in_data), .sent(sent[d]));
        sumfirst #(.DEPTH(d)) dut (.clk, .rst, .in_valid, .in_ready, .in_data, .out_valid, .out_ready, .out_data);
        assign out_ready = 1'b1;

        // 第 n 包是 4n+1 … 4n+4，前面先来它们的和
        assign sum  = 8'(4 * (4 * n) + 10);
        assign want = (k == 0) ? sum : 8'(4 * n + k);
        always @(posedge clk) begin
            if (rst) begin
                k <= 0; n <= 0; got[d] <= 0; idle[d] <= 0;
            end else begin
                idle[d] <= idle[d] + 1;
                if (out_valid && out_ready) begin
                    idle[d] <= 0;
                    got[d]  <= got[d] + 1;
                    if (out_data !== want) begin
                        bad++;
                        $display("FAIL  %0t ps：深度 %0d，第 %0d 包的第 %0d 个应当是 %h，收到 %h", $time, d, n, k, want, out_data);
                    end
                    if (k == 4) begin k <= 0; n <= n + 1; end
                    else        k <= k + 1;
                end
            end
        end
    end

    initial begin
        $dumpfile("build/sumfirst.vcd");
        $dumpvars(0, tb_sumfirst);
        rst = 1'b1;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (3000) @(negedge clk);
        for (int d = 1; d <= 4; d++) begin
            if (got[d] == 1000)                 $display("深度 %0d：200 包全部送完", d);
            else if (got[d] == 0 && idle[d] > 2000) $display("深度 %0d：卡死，收进去 %0d 个字节之后再也不动，一个字节也没送出来", d, sent[d]);
            else begin bad++; $display("FAIL  深度 %0d：送出来 %0d 个字节", d, got[d]); end
        end
        if (bad != 0) $fatal(1, "sumfirst：有 %0d 处不对", bad);
        $display("PASS  sumfirst：没有卡死的那几份，内容都对");
        $finish;
    end
endmodule
