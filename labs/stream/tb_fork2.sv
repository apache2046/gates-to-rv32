// 一份给两家：两个下游快慢不同，各自都要收到完整的一串，不许少、不许重
`timescale 1ns/1ps
module tb_fork2;
    logic       clk = 1'b0;
    logic       rst, shy;
    logic       in_valid, in_ready, a_valid, a_ready, b_valid, b_ready;
    logic [7:0] in_data, a_data, b_data;
    int         src_pct, a_pct, b_pct, sent, a_got, b_got, a_bad, b_bad, a_rule, b_rule;

    fork2 #(.WIDTH(8)) dut (.*);

    rand_src  src (.clk, .rst, .pct(src_pct), .limit(2000), .valid(in_valid), .ready(in_ready), .data(in_data), .sent);
    rand_sink ka  (.clk, .rst, .pct(a_pct), .shy, .valid(a_valid), .ready(a_ready), .data(a_data), .got(a_got), .errors(a_bad));
    rand_sink kb  (.clk, .rst, .pct(b_pct), .shy, .valid(b_valid), .ready(b_ready), .data(b_data), .got(b_got), .errors(b_bad));
    hs_watch #(.NAME("A 口")) wa (.clk, .rst, .valid(a_valid), .ready(a_ready), .data(a_data), .errors(a_rule));
    hs_watch #(.NAME("B 口")) wb (.clk, .rst, .valid(b_valid), .ready(b_ready), .data(b_data), .errors(b_rule));

    always #5 clk = ~clk;

    task automatic run(input int sp, input int ap, input int bp, input logic sh);
        @(negedge clk) rst = 1'b1;
        src_pct = sp; a_pct = ap; b_pct = bp; shy = sh;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 60000 && (a_got < 2000 || b_got < 2000) && a_bad + b_bad + a_rule + b_rule == 0; i++) @(negedge clk);
        repeat (20) @(negedge clk);
        if (a_bad + b_bad != 0)            $fatal(1, "fork2：有一家收到的数不对");
        if (a_rule + b_rule != 0)          $fatal(1, "fork2：违反了握手的规矩");
        if (a_got != 2000 || b_got != 2000) $fatal(1, "fork2：送了 %0d 个，A 收到 %0d 个，B 收到 %0d 个", sent, a_got, b_got);
    endtask

    initial begin
        $dumpfile("build/fork2.vcd");
        $dumpvars(0, tb_fork2);
        rst = 1'b1; src_pct = 0; a_pct = 0; b_pct = 0; shy = 1'b0;
        run(100, 100, 100, 1'b0);
        run(100, 100,  30, 1'b0);
        run( 60,  50,  50, 1'b0);
        run( 80,  70,  40, 1'b1);
        $display("PASS  fork2：4 种快慢搭配，两家都收到完整的 2000 个");
        $finish;
    end
    initial #100000 $dumpoff;                  // 后面都是随机测试，波形不记了
endmodule
