// 练习 ff_rst_en 的测试台：随机 400 拍，再按 rst、en 的四种组合分别数错误
`timescale 1ns/1ps
module tb_ff_rst_en;
    logic clk = 0, rst = 1, en = 1, d = 0, want = 0;
    logic q;
    int   n [4], wrong [4], bad = 0;            // 下标是 {rst, en}

    ff_rst_en dut (.clk(clk), .rst(rst), .en(en), .d(d), .q(q));
    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/ex_ff_rst_en.vcd");
        $dumpvars(0, tb_ff_rst_en);
        for (int k = 0; k < 4; k++) begin n[k] = 0; wrong[k] = 0; end
        for (int i = 0; i < 400; i++) begin
            @(negedge clk);
            if (i > 0) begin rst = ($urandom_range(0, 3) == 0); en = 1'($urandom); d = 1'($urandom); end
            @(posedge clk);
            if (rst)     want = 1'b0;
            else if (en) want = d;
            #1;
            n[{rst, en}]++;
            if (q !== want) begin wrong[{rst, en}]++; bad++; end
            want = q;                           // 每一拍都从实际的值接着比
        end
        for (int k = 0; k < 4; k++)
            $display("  rst=%b en=%b：%3d 拍，错 %0d 拍", k[1], k[0], n[k], wrong[k]);
        if (bad != 0) begin
            $display("FAIL  ff_rst_en：400 拍里有 %0d 拍不对", bad);
            $fatal(1);
        end
        $display("PASS  ff_rst_en：四种组合都对");
        $finish;
    end
endmodule
