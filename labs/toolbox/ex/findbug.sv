// 练习 findbug：这份测试台太弱了。给它加上检查，让它能抓住 findbug/ 里两份写错的 or3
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
        check(1'b1, 1'b0, 1'b0, 1'b1);
        // 在这里继续加
        $display("PASS  or3");
        $finish;
    end
endmodule
