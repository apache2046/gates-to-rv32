`timescale 1ns/1ps
module tb_nibbles;
    logic [7:0]  d, swapped, reversed;
    logic [15:0] twice;
    logic        msb;

    nibbles dut (.*);

    task automatic check(input logic [7:0] td, input logic [7:0] sw, input logic [7:0] rv);
        d = td; #10;
        $display("d=%h (%b)  swapped=%h  reversed=%b  twice=%h  msb=%b", d, d, swapped, reversed, twice, msb);
        if (swapped !== sw || reversed !== rv || twice !== {td, td} || msb !== td[7])
            $fatal(1, "nibbles 结果不对");
    endtask

    initial begin
        $dumpfile("build/nibbles.vcd");
        $dumpvars(0, tb_nibbles);
        check(8'hA5, 8'h5A, 8'hA5);     // 1010_0101 颠倒后还是自己
        check(8'h3C, 8'hC3, 8'h3C);
        check(8'h81, 8'h18, 8'h81);
        check(8'h0F, 8'hF0, 8'hF0);
        check(8'hC1, 8'h1C, 8'h83);
        $display("PASS  nibbles");
        $finish;
    end
endmodule
