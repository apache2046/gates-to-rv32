// or3 的测试台：真值表的 8 行全部检查
`timescale 1ns/1ps
module tb_or3;
    logic a, b, c, y;

    or3 dut (.a(a), .b(b), .c(c), .y(y));

    task automatic check(input logic va, input logic vb, input logic vc, input logic want);
        a = va; b = vb; c = vc;
        #10;
        if (y !== want) begin
            $display("FAIL  or3：a=%b b=%b c=%b 时 y=%b，应当是 %b", a, b, c, y, want);
            $fatal(1);
        end
    endtask

    initial begin
        //    a     b     c     应当的 y
        check(1'b0, 1'b0, 1'b0, 1'b0);
        check(1'b0, 1'b0, 1'b1, 1'b1);
        check(1'b0, 1'b1, 1'b0, 1'b1);
        check(1'b0, 1'b1, 1'b1, 1'b1);
        check(1'b1, 1'b0, 1'b0, 1'b1);
        check(1'b1, 1'b0, 1'b1, 1'b1);
        check(1'b1, 1'b1, 1'b0, 1'b1);
        check(1'b1, 1'b1, 1'b1, 1'b1);
        $display("PASS  or3");
        $finish;
    end
endmodule
