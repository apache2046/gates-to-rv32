`timescale 1ns/1ps
module tb_sr_latch;
    logic s = 0, r = 0;
    wire  q, qn;
    int   errors = 0, toggles = 0;
    logic counting = 0;

    sr_latch dut (.*);

    always @(q) if (counting) toggles++;

    task automatic expect_q(input logic want, input string what);
        if (q !== want || qn !== ~want) begin
            $display("FAIL %s：q=%b qn=%b，应为 q=%b qn=%b", what, q, qn, want, ~want);
            errors++;
        end
    endtask

    initial begin
        $dumpfile("build/sr_latch.vcd");
        $dumpvars(0, tb_sr_latch);

        #10;                                    // 刚上电：没有人告诉过它该是 0 还是 1
        if (q !== 1'bx) begin $display("FAIL 上电后 q 应为 x，实际 %b", q); errors++; end

        s = 1; #10; expect_q(1, "置位");
        s = 0; #10; expect_q(1, "松开 s 之后保持");
        r = 1; #10; expect_q(0, "复位");
        r = 0; #10; expect_q(0, "松开 r 之后保持");
        s = 1; #10; expect_q(1, "再次置位");
        s = 0; #10;

        // 不该出现的输入：s、r 同时为 1，两个输出都被压成 0，q 和 qn 不再互为反相
        s = 1; r = 1; #10;
        if (q !== 1'b0 || qn !== 1'b0) begin $display("FAIL s=r=1 时 q=%b qn=%b", q, qn); errors++; end

        // 再同时松开：两个门同时发现“对方是 0”，一起变 1；又同时发现“对方是 1”，一起变 0……
        counting = 1; s = 0; r = 0; #15; counting = 0;

        if (errors != 0) $fatal(1, "sr_latch：%0d 处不符", errors);
        $display("PASS  sr_latch：置位、复位、保持都对；s、r 同时松开后的 15 ns 里，q 来回翻了 %0d 次", toggles);
        $finish;
    end
endmodule
