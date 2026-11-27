// 多周期除法器的测试台。不另算一遍商，只验“商 × 除数 + 余数 = 被除数，且余数 < 除数”。
`timescale 1ns/1ps
module tb_divseq;
    localparam int N = 16;

    logic         clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic [N-1:0] a = '0, b = '0, q, r;

    divseq #(.N(N)) dut (.*);

    always #5 clk = ~clk;

    int unsigned rng = 32'h2468_ACE1;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    int errors = 0, total = 0, max_cycles = 0;

    task automatic divide(input logic [N-1:0] x, input logic [N-1:0] y);
        int k;
        @(negedge clk);
        a = x; b = y; start = 1'b1;
        @(negedge clk);
        start = 1'b0;
        k = 1;
        while (!done && k < 4 * N) begin
            @(negedge clk);
            k++;
        end
        total++;
        if (k > max_cycles) max_cycles = k;
        if (!done) begin
            if (errors < 4) $display("FAIL  %0d ÷ %0d：等了 %0d 拍也没等到 done", x, y, k);
            errors++;
        end else if (y != 0 && (32'(q) * 32'(y) + 32'(r) !== 32'(x) || r >= y)) begin
            if (errors < 4) $display("FAIL  %0d ÷ %0d：得到商 %0d 余 %0d", x, y, q, r);
            errors++;
        end
    endtask

    initial begin
        if ($test$plusargs("wave")) begin
            $dumpfile("build/divseq.vcd");
            $dumpvars(0, tb_divseq);
        end
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        divide(16'd200, 16'd7);
        if (errors == 0) $display("200 ÷ 7 = %0d 余 %0d，用了 %0d 拍", q, r, max_cycles);
        divide(16'd0, 16'd5);
        divide(16'd65535, 16'd1);
        divide(16'd65535, 16'd65535);
        divide(16'd1234, 16'd40000);
        divide(16'd1234, 16'd0);
        if (errors == 0) $display("1234 ÷ 0：商 %h，余数 %0d（没有卡住）", q, r);
        for (int i = 0; i < 2000; i++) divide(N'(rnd()), N'(rnd() >> (rnd() % 16)));
        if (errors != 0) $fatal(1, "tb_divseq：%0d 次除法里有 %0d 次不对", total, errors);
        $display("PASS  divseq：%0d 次除法全对，每次 %0d 拍", total, max_cycles);
        $finish;
    end
endmodule
