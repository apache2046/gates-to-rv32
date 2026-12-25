// mux2 的测试台：把真值表的 8 行依次加到输入上，核对输出
`timescale 1ns/1ps
module tb_mux2;
    logic a, b, sel;    // 由测试台驱动
    logic y;            // 由被测电路驱动

    mux2 dut (.a(a), .b(b), .sel(sel), .y(y));

    // 加一组输入，等 10 ns，再和期望值比较
    task automatic check(input logic va, input logic vb, input logic vs, input logic want);
        a = va; b = vb; sel = vs;
        #10;
        if (y !== want) begin
            $display("FAIL  mux2：%0t ns，a=%b b=%b sel=%b 时 y=%b，应当是 %b",
                     $time, a, b, sel, y, want);
            $fatal(1, "mux2 和真值表不符");
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/mux2.vcd");
        $dumpvars(0, tb_mux2);
        //    a     b     sel   应当的 y
        check(1'b0, 1'b0, 1'b0, 1'b0);
        check(1'b1, 1'b0, 1'b0, 1'b1);    // sel = 0：y 跟着 a
        check(1'b0, 1'b1, 1'b0, 1'b0);
        check(1'b1, 1'b1, 1'b0, 1'b1);
        check(1'b0, 1'b0, 1'b1, 1'b0);
        check(1'b1, 1'b0, 1'b1, 1'b0);    // sel = 1：y 跟着 b
        check(1'b0, 1'b1, 1'b1, 1'b1);
        check(1'b1, 1'b1, 1'b1, 1'b1);
        $display("PASS  mux2：真值表的 8 行全部符合");
        $finish;
    end
endmodule
