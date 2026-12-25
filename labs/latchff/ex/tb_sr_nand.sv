// 练习 sr_nand 的测试台：依次置位、保持、复位、保持，每一步都看 q 和 qn
`timescale 1ns/1ps
module tb_sr_nand;
    logic sn = 1, rn = 1;
    wire  q, qn;
    int   bad = 0;

    sr_nand dut (.sn(sn), .rn(rn), .q(q), .qn(qn));

    task automatic step(input logic s, input logic r, input logic want, input string what);
        sn = s; rn = r;
        #10;
        if (q === want && qn === ~want) $display("  sn=%b rn=%b   q=%b qn=%b   对：%s", s, r, q, qn, what);
        else begin
            $display("  sn=%b rn=%b   q=%b qn=%b   错，q 应当是 %b：%s", s, r, q, qn, want, what);
            bad++;
        end
    endtask

    initial begin
        $dumpfile("build/ex_sr_nand.vcd");
        $dumpvars(0, tb_sr_nand);
        step(0, 1, 1, "置位");
        step(1, 1, 1, "保持 1");
        step(1, 0, 0, "复位");
        step(1, 1, 0, "保持 0");
        step(0, 1, 1, "再置位");
        step(1, 1, 1, "保持 1");
        if (bad != 0) begin
            $display("FAIL  sr_nand：6 步里有 %0d 步不对", bad);
            $fatal(1);
        end
        $display("PASS  sr_nand");
        $finish;
    end
endmodule
