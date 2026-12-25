// opsel 的测试台：a、b 不动，把四种操作码依次试一遍
`timescale 1ns/1ps
module tb_opsel;
    logic [1:0] op;
    logic [7:0] a, b, y;

    opsel dut (.op(op), .a(a), .b(b), .y(y));

    task automatic check(input logic [1:0] vop, input logic [7:0] want);
        op = vop;
        #10;
        if (y !== want) begin
            $display("FAIL  opsel：op=%b 时 y=%h，应当是 %h", op, y, want);
            $fatal(1);
        end
    endtask

    initial begin
        $dumpfile("build/opsel.vcd");
        $dumpvars(0, tb_opsel);
        a = 8'h0F;
        b = 8'h35;
        check(2'b00, 8'h44);    // 0F + 35
        check(2'b01, 8'hDA);    // 0F - 35，不够减，留下低 8 位
        check(2'b10, 8'h05);    // 0F & 35
        check(2'b11, 8'h3F);    // 0F | 35
        check(2'b00, 8'h44);
        $display("PASS  opsel：四种运算都对");
        $finish;
    end
endmodule
