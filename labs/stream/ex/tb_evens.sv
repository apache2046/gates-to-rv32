// 上游送 1、2、3 ……，下游应当依次收到 2、4、6 ……
`timescale 1ns/1ps
module tb_evens;
    logic       clk = 1'b0;
    logic       rst, shy, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;
    int         sp, kp, sent, got, bad, rule, odd;

    evens dut (.*);
    rand_src  #(.START(1)) src (.clk, .rst, .pct(sp), .limit(1000), .valid(in_valid), .ready(in_ready), .data(in_data), .sent);
    // 偶数的高 7 位正好是 1、2、3 ……，最低位单独查
    rand_sink #(.WIDTH(7), .START(1)) snk (.clk, .rst, .pct(kp), .shy, .valid(out_valid), .ready(out_ready), .data(out_data[7:1]), .got, .errors(bad));
    hs_watch  #(.NAME("出口")) eye (.clk, .rst, .valid(out_valid), .ready(out_ready), .data(out_data), .errors(rule));

    always #5 clk = ~clk;
    always @(posedge clk) begin
        if (rst) odd <= 0;
        else if (out_valid && out_ready && out_data[0] !== 1'b0) begin
            odd <= odd + 1;
            if (odd == 0) $display("FAIL  %0t ps：放过去了一个奇数 %h", $time, out_data);
        end
    end

    task automatic run(input int s, input int k, input logic sh);
        @(negedge clk) rst = 1'b1;
        sp = s; kp = k; shy = sh;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 20000 && got < 500 && bad + rule + odd == 0; i++) @(negedge clk);
        repeat (5) @(negedge clk);
        if (odd != 0)   $fatal(1, "evens：奇数应当扔掉");
        if (bad != 0)   $fatal(1, "evens：收到的偶数不对");
        if (rule != 0)  $fatal(1, "evens：出口上违反了握手的规矩");
        if (got != 500) $fatal(1, "evens：应当收到 500 个偶数，只收到 %0d 个", got);
    endtask

    initial begin
        $dumpfile("build/evens.vcd");
        $dumpvars(0, tb_evens);
        // 出口堵死：1 是奇数，应当照样收下；2 是偶数，要停在这里等
        rst = 1'b1; sp = 100; kp = 0; shy = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (20) @(negedge clk);
        if (out_valid === 1'b1 && out_data === 8'd1) $fatal(1, "evens：奇数 1 被送到了出口上，应当收下来扔掉");
        if (sent == 0) $fatal(1, "evens：下游没有准备好的时候，奇数 1 也应当马上收下");
        if (sent != 1 || out_valid !== 1'b1 || out_data !== 8'd2) $fatal(1, "evens：偶数 2 应当停在出口上等（现在收下了 %0d 个）", sent);
        run(100, 100, 1'b0);
        run(100,  40, 1'b0);
        run( 50,  50, 1'b1);
        $display("PASS  evens：偶数一个不少，奇数一个没有");
        $finish;
    end
endmodule
