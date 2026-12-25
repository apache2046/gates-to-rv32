`timescale 1ns/1ps
module tb_halfadd;
    logic a, b, s, c;
    int   errors = 0;

    halfadd dut (.*);

    initial begin
        for (int i = 0; i < 4; i++) begin
            {a, b} = i[1:0]; #1;
            $display("  %b + %b = %b%b", a, b, c, s);
            if (int'({c, s}) !== $countones({a, b})) errors++;
        end
        if (errors != 0) $fatal(1, "FAIL  halfadd：4 种输入里有 %0d 种不对", errors);
        $display("PASS  halfadd：4 种输入全部正确");
        $finish;
    end
endmodule
