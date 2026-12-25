// 练习 t_from_d 的测试台：先复位，再随机送 200 拍的 t，偶尔复位
`timescale 1ns/1ps
module tb_t_from_d;
    logic clk = 0, rst = 1, t = 0, want = 0;
    logic q;
    int   bad = 0;

    t_from_d dut (.clk(clk), .rst(rst), .t(t), .q(q));
    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/ex_t_from_d.vcd");
        $dumpvars(0, tb_t_from_d);
        for (int i = 0; i < 200; i++) begin
            @(negedge clk);
            rst = (i < 2) || ($urandom_range(0, 15) == 0);
            t   = 1'($urandom);
            @(posedge clk);
            if (rst)    want = 1'b0;
            else if (t) want = ~want;
            #1;
            if (q !== want) begin
                if (bad < 4) $display("  第 %0d 拍，rst=%b t=%b：q=%b，应当是 %b", i, rst, t, q, want);
                bad++;
                want = q;                       // 从实际的值接着往下比，不让一处错误连累后面
                if (q === 1'bx) want = 1'b0;
            end
        end
        if (bad != 0) begin
            $display("FAIL  t_from_d：200 拍里有 %0d 拍不对", bad);
            $fatal(1);
        end
        $display("PASS  t_from_d：200 拍都对");
        $finish;
    end
endmodule
