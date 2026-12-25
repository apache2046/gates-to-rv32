module tb_onemul;
    logic               clk = 1'b0, rst = 1'b1, start = 1'b0, done;
    logic signed [15:0] a = 16'd0, b = 16'd0, c = 16'd0, d = 16'd0;
    logic signed [32:0] re, im, want_re, want_im;
    int                 wait_n;
    onemul dut (.*);
    always #5 clk = ~clk;
    initial begin
        repeat (3) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 500; i++) begin
            {a, b, c, d} = {$urandom, $urandom};
            if (i < 16) {a, b, c, d} = {i[0] ? 16'h8000 : 16'h7fff, i[1] ? 16'h8000 : 16'h7fff, i[2] ? 16'h8000 : 16'h7fff, i[3] ? 16'h8000 : 16'h7fff};
            want_re = 33'(a) * 33'(c) - 33'(b) * 33'(d);
            want_im = 33'(a) * 33'(d) + 33'(b) * 33'(c);
            start = 1'b1;
            @(negedge clk);
            start = 1'b0;
            {a, b, c, d} = {$urandom, $urandom};
            for (wait_n = 0; !done && wait_n < 8; wait_n++) @(negedge clk);
            if (!done || re !== want_re || im !== want_im) begin
                $display("FAIL  第 %0d 次：%s；应当是 %0d + j(%0d)，得到 %0d + j(%0d)", i, done ? "结果不对" : "等了 8 个周期没有 done", want_re, want_im, re, im);
                $fatal(1);
            end
            repeat ($urandom_range(2)) @(negedge clk);
        end
        $display("功能正确：500 组数，包括最大和最小的");
        $finish;
    end
endmodule
