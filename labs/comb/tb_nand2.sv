// nand2 的测试台：每一步都打印出来，方便看出“慢了一步”
`timescale 1ns/1ps
module tb_nand2;
    logic a, b, y, want;
    int   bad = 0;

    nand2 dut (.a(a), .b(b), .y(y));

    task automatic check(input logic va, input logic vb);
        a = va; b = vb;
        want = !(va && vb);
        #10;
        if (y === want) $display("  a=%b b=%b   y=%b", a, b, y);
        else begin
            $display("  a=%b b=%b   y=%b   ✗ 应当是 %b", a, b, y, want);
            bad++;
        end
    endtask

    initial begin
        $dumpfile("build/nand2.vcd");
        $dumpvars(0, tb_nand2);
        check(1'b0, 1'b0);
        check(1'b1, 1'b0);
        check(1'b1, 1'b1);
        check(1'b0, 1'b1);
        check(1'b0, 1'b0);
        if (bad != 0) begin
            $display("FAIL  nand2：5 步里有 %0d 步不对", bad);
            $fatal(1);
        end
        $display("PASS  nand2：每一步都对");
        $finish;
    end
endmodule
