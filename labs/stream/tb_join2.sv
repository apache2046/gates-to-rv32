// 两份合一份：A 路送 00、01、02 ……，B 路送 40、41、42 ……，合出来的每一对都要对得上
`timescale 1ns/1ps
module tb_join2;
    logic        clk = 1'b0;
    logic        rst, shy;
    logic        a_valid, a_ready, b_valid, b_ready, out_valid, out_ready;
    logic [7:0]  a_data, b_data;
    logic [15:0] out_data;
    int          a_pct, b_pct, k_pct, a_sent, b_sent, got, bad, rule, pair_bad;

    join2 #(.WIDTH(8)) dut (.*);

    rand_src #(.START(0))   sa (.clk, .rst, .pct(a_pct), .limit(2000), .valid(a_valid), .ready(a_ready), .data(a_data), .sent(a_sent));
    rand_src #(.START(64))  sb (.clk, .rst, .pct(b_pct), .limit(2000), .valid(b_valid), .ready(b_ready), .data(b_data), .sent(b_sent));
    rand_sink               k  (.clk, .rst, .pct(k_pct), .shy, .valid(out_valid), .ready(out_ready), .data(out_data[7:0]), .got, .errors(bad));
    hs_watch #(.NAME("出口"), .WIDTH(16)) w (.clk, .rst, .valid(out_valid), .ready(out_ready), .data(out_data), .errors(rule));

    always #5 clk = ~clk;

    always @(posedge clk) begin
        if (rst) pair_bad <= 0;
        else if (out_valid && out_ready && out_data[15:8] !== out_data[7:0] + 8'd64) begin
            pair_bad <= pair_bad + 1;
            if (pair_bad == 0) $display("FAIL  %0t ps：配错了对，A 是 %h，B 是 %h", $time, out_data[7:0], out_data[15:8]);
        end
    end

    task automatic run(input int ap, input int bp, input int kp, input logic sh);
        @(negedge clk) rst = 1'b1;
        a_pct = ap; b_pct = bp; k_pct = kp; shy = sh;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 60000 && got < 2000 && bad + rule + pair_bad == 0; i++) @(negedge clk);
        repeat (20) @(negedge clk);
        if (bad + pair_bad != 0) $fatal(1, "join2：收到的数不对");
        if (rule != 0)           $fatal(1, "join2：违反了握手的规矩");
        if (got != 2000 || a_sent != 2000 || b_sent != 2000) $fatal(1, "join2：A 送出 %0d 个，B 送出 %0d 个，合成 %0d 对", a_sent, b_sent, got);
    endtask

    initial begin
        $dumpfile("build/join2.vcd");
        $dumpvars(0, tb_join2);
        rst = 1'b1; a_pct = 0; b_pct = 0; k_pct = 0; shy = 1'b0;
        run(100, 100, 100, 1'b0);
        run(100,  30, 100, 1'b0);
        run( 50,  60,  50, 1'b0);
        run( 40,  70,  80, 1'b1);
        $display("PASS  join2：4 种快慢搭配，2000 对都配得上");
        $finish;
    end
    initial #100000 $dumpoff;                  // 后面都是随机测试，波形不记了
endmodule
