// balance 的测试台：每个周期一组新的像素和一个新的门限，结果应当隔 3 个上升沿出来，一个不错
`timescale 1ns/1ps
module tb_balance;
    logic        clk = 1'b0, rst = 1'b1;
    logic        in_valid = 1'b0;
    logic [31:0] a = '0, b = '0;
    logic [9:0]  limit = '0;
    logic        out_valid, match;
    logic [9:0]  sad;

    balance dut (.clk(clk), .rst(rst), .in_valid(in_valid), .a(a), .b(b), .limit(limit), .out_valid(out_valid), .sad(sad), .match(match));

    always #5 clk = ~clk;

    function automatic logic [9:0] diff(input logic [31:0] x, input logic [31:0] y);
        int t, p, q;
        t = 0;
        for (int i = 0; i < 4; i++) begin
            p = int'(x[8*i +: 8]);
            q = int'(y[8*i +: 8]);
            if (p > q) t += p - q; else t += q - p;
        end
        diff = 10'(t);
    endfunction

    task automatic fail(input string why);
        $display("FAIL  balance：%0t ns，%s", $time, why);
        $fatal(1);
    endtask

    // 三级的影子：每一级里有没有数据、总数和门限各是几
    logic [2:0] v = '0;
    logic [9:0] s [3], m [4];
    int         got = 0;

    always @(posedge clk) begin
        s[2] = s[1]; s[1] = s[0]; s[0] = diff(a, b);
        m[3] = m[2]; m[2] = m[1]; m[1] = m[0]; m[0] = limit;
        v    = rst ? 3'b000 : {v[1:0], in_valid};
        #1;
        if (out_valid !== v[2]) fail($sformatf("out_valid = %b，应当是 %b：标志走的级数和要求的 3 级对不上，或者没有复位", out_valid, v[2]));
        if (out_valid) begin
            if (sad !== s[2]) fail($sformatf("sad = %0d，应当是 %0d", sad, s[2]));
            if (match !== (s[2] <= m[2])) begin
                if (match === (s[2] <= m[1])) fail("sad 对，match 不对：像是拿了后一组数据的门限来比。limit 也要陪着数据走");
                else                          fail("sad 对，match 不对：limit 有没有陪着数据走够级数？");
            end
            got++;
        end
    end

    initial begin
        $timeformat(-9, 0, "", 0);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 4000; i++) begin
            in_valid = ($urandom % 4) != 0;
            a = $urandom; b = $urandom;
            if ($urandom % 2 == 0) b = a ^ ($urandom & 32'h0F0F_0F0F);     // 一半的时候让两块差不多，门限才有意义
            limit = 10'(diff(a, b) + 10'($urandom % 5) - 10'd2);           // 门限就在总数附近，差一组就会判错
            rst = (i % 500 == 499);
            @(negedge clk);
        end
        $display("PASS  balance：%0d 组都对，结果隔 3 个上升沿出来", got);
        $finish;
    end
endmodule
