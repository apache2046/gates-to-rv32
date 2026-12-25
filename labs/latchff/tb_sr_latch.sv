// sr_latch 的测试台：置位、复位、保持，最后试一次“两个都按，再同时松开”
`timescale 1ns/1ps
module tb_sr_latch;
    logic s = 0, r = 0;
    wire  q, qn;
    int   bad = 0, flips = 0;
    logic counting = 0;

    sr_latch dut (.s(s), .r(r), .q(q), .qn(qn));

    always @(q) if (counting) flips++;

    // 等 10 ns，再看 q 是不是应当的值，qn 是不是它的反
    task automatic expect_q(input logic want, input string what);
        #10;
        if (q !== want || qn !== ~want) begin
            $display("  %s：q=%b qn=%b，应当是 q=%b qn=%b", what, q, qn, want, ~want);
            bad++;
        end
    endtask

    initial begin
        $dumpfile("build/sr_latch.vcd");
        $dumpvars(0, tb_sr_latch);
        #10;
        $display("上电 10 ns 后，还没有按过任何一个：q=%b qn=%b", q, qn);

        s = 1; expect_q(1, "按下 s");
        s = 0; expect_q(1, "松开 s，应当保持 1");
        r = 1; expect_q(0, "按下 r");
        r = 0; expect_q(0, "松开 r，应当保持 0");
        s = 1; expect_q(1, "再按 s");
        s = 0; expect_q(1, "松开 s，应当保持 1");

        s = 1; r = 1; #10;
        $display("s、r 同时按住：q=%b qn=%b", q, qn);

        counting = 1;
        s = 0; r = 0; #15;                 // 同时松开
        counting = 0;
        $display("s、r 同时松开后的 15 ns 里，q 翻了 %0d 次", flips);

        if (bad != 0) begin
            $display("FAIL  sr_latch：%0d 处不对", bad);
            $fatal(1);
        end
        $display("PASS  sr_latch：置位、复位、保持都正确");
        $finish;
    end
endmodule
