`timescale 1ns/1ps
module tb_sr_nand;
    logic sn = 1, rn = 1;
    wire  q, qn;
    int   errors = 0;

    sr_nand dut (.*);

    task automatic expect_q(input logic want, input string what);
        if (q !== want || qn !== ~want) begin
            $display("FAIL %s：q=%b qn=%b，应为 q=%b qn=%b", what, q, qn, want, ~want);
            errors++;
        end
    endtask

    initial begin
        #10;
        sn = 0; #10; expect_q(1, "sn = 0：置位");
        sn = 1; #10; expect_q(1, "松开之后保持");
        rn = 0; #10; expect_q(0, "rn = 0：复位");
        rn = 1; #10; expect_q(0, "松开之后保持");
        sn = 0; #10; expect_q(1, "再次置位");
        sn = 1; #10; expect_q(1, "保持");
        if (errors != 0) $fatal(1, "sr_nand：%0d 处不符", errors);
        $display("PASS  sr_nand：低有效的置位、复位、保持都对");
        $finish;
    end
endmodule
