`timescale 1ns/1ps
module tb_opsel;
    logic [1:0] op;
    logic [7:0] a, b, y;

    opsel dut (.*);

    task automatic check(input logic [1:0] top, input logic [7:0] want);
        op = top; #10;
        if (y !== want) $fatal(1, "op=%b  y=%h，期望 %h", op, y, want);
    endtask

    initial begin
        $dumpfile("build/opsel.vcd");
        $dumpvars(0, tb_opsel);
        a = 8'h0F; b = 8'h35;
        check(2'b00, 8'h44);     // 0F + 35
        check(2'b01, 8'hDA);     // 0F - 35
        check(2'b10, 8'h05);     // 0F & 35
        check(2'b11, 8'h3F);     // 0F | 35
        check(2'b00, 8'h44);
        $display("PASS  opsel");
        $finish;
    end
endmodule
