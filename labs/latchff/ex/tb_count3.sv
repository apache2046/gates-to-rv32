// 练习 count3 的测试台：先连数 10 拍，把数到的值印出来；再随机开关 en，数 200 拍
`timescale 1ns/1ps
module tb_count3;
    logic clk = 0, rst = 1, en = 0;
    logic q2, q1, q0;
    int   want = 0, got, bad = 0;

    count3 dut (.clk(clk), .rst(rst), .en(en), .q2(q2), .q1(q1), .q0(q0));
    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/ex_count3.vcd");
        $dumpvars(0, tb_count3);
        @(posedge clk); #1;
        $write("  连数 10 拍：");
        for (int i = 0; i < 210; i++) begin
            @(negedge clk);
            rst = 1'b0;
            en  = (i < 10) || 1'($urandom);
            @(posedge clk);
            if (en) want = (want + 1) % 8;
            #1;
            got = 4 * q2 + 2 * q1 + q0;
            if (i < 10) $write(" %0d", got);
            if (i == 9) $write("\n");
            if ({q2, q1, q0} !== 3'(want)) begin
                if (bad == 0 && i >= 10) $display("  最早错在第 %0d 拍：en=%b，应当是 %0d，读到 %0d", i + 1, en, want, {q2, q1, q0});
                bad++;
            end
        end
        if (bad != 0) begin
            $display("  应当是：     1 2 3 4 5 6 7 0 1 2");
            $display("FAIL  count3：210 拍里有 %0d 拍不对", bad);
            $fatal(1);
        end
        $display("PASS  count3：210 拍都对，en 为 0 时停住");
        $finish;
    end
endmodule
