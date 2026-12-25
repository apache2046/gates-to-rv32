// 送 0、1、2 ……，应当依次收到它们的平方
`timescale 1ns/1ps
module tb_wrap;
    logic        clk = 1'b0;
    logic        rst, shy, in_valid, in_ready, out_valid, out_ready;
    logic [7:0]  in_data;
    logic [15:0] out_data, want;
    logic [7:0]  idx;                             // 第几个结果，取低 8 位（和上游送的数一样会绕回）
    int          sp, kp, sent, got, bad, rule, cycle;

    wrap dut (.*);
    rand_src src (.clk, .rst, .pct(sp), .limit(300), .valid(in_valid), .ready(in_ready), .data(in_data), .sent);
    hs_watch #(.NAME("出口"), .WIDTH(16)) eye (.clk, .rst, .valid(out_valid), .ready(out_ready), .data(out_data), .errors(rule));

    always #5 clk = ~clk;
    always @(negedge clk) out_ready <= !rst && (int'($urandom % 100) < kp) && (!shy || out_valid === 1'b1);

    assign idx  = 8'(got);
    assign want = 16'(idx) * 16'(idx);
    always @(posedge clk) begin
        if (rst) begin
            got <= 0; bad <= 0; cycle <= 0;
        end else begin
            cycle <= cycle + 1;
            if (out_valid && out_ready) begin
                got <= got + 1;
                if (out_data !== want) begin
                    bad <= bad + 1;
                    if (bad == 0) $display("FAIL  %0t ps：第 %0d 个结果应当是 %0d，收到 %0d", $time, got + 1, want, out_data);
                end
            end
        end
    end

    task automatic run(input int s, input int k, input logic sh, input int limit);
        @(negedge clk) rst = 1'b1;
        sp = s; kp = k; shy = sh;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 20000 && got < 300 && bad + rule == 0; i++) @(negedge clk);
        if (bad != 0)   $fatal(1, "wrap：结果不对，多半是前面丢了一个");
        if (rule != 0)  $fatal(1, "wrap：结果没有一直举着");
        if (got != 300) $fatal(1, "wrap：送进去 %0d 个，只出来 %0d 个结果", sent, got);
        if (limit != 0 && cycle > limit) $fatal(1, "wrap：300 个用了 %0d 个周期，不应当超过 %0d", cycle, limit);
    endtask

    initial begin
        $dumpfile("build/wrap.vcd");
        $dumpvars(0, tb_wrap);
        rst = 1'b1; sp = 0; kp = 0; shy = 1'b0;
        run(100, 100, 1'b0, 3020);
        run(100,  10, 1'b0, 0);
        run( 20,  50, 1'b0, 0);
        run( 70,  30, 1'b1, 0);
        $display("PASS  wrap：1200 个平方，一个不丢");
        $finish;
    end
endmodule
