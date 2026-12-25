`timescale 1ns/1ps
// 65536 对全部试一遍。标准答案在 32 位整数里算，不会借位
module tb_sub8;
    logic [7:0] a, b, y;
    logic       carry;
    int         errors = 0, ia, ib;

    sub8 dut (.*);

    task automatic show(input logic [7:0] ta, input logic [7:0] tb);
        a = ta; b = tb; #1;
        $display("  %3d - %3d = %3d   carry=%b", a, b, y, carry);
    endtask

    initial begin
        show(8'd7, 8'd5);
        show(8'd5, 8'd7);
        show(8'd5, 8'd5);
        for (int i = 0; i < 65536; i++) begin
            {a, b} = i[15:0]; #1;
            ia = int'(a); ib = int'(b);
            if (int'(y) !== ((ia - ib) & 255) || carry !== (ia >= ib)) begin
                if (errors < 2) $display("  %0d - %0d 得到 %0d、carry=%b", a, b, y, carry);
                errors++;
            end
        end
        if (errors != 0) $fatal(1, "FAIL  sub8：65536 对里有 %0d 对不对", errors);
        $display("PASS  sub8：65536 对全部正确，carry 为 1 的恰好是 a >= b 的那些");
        $finish;
    end
endmodule
