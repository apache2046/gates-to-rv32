// mux2 的测试台：每次只动一个输入，输出都应当跟上。发现不对先记下来，全部试完再下结论
`timescale 1ns/1ps
module tb_mux2;
    logic a, b, sel, y;
    int   bad = 0;

    mux2 dut (.a(a), .b(b), .sel(sel), .y(y));

    task automatic check(input logic va, input logic vb, input logic vs, input logic want);
        a = va; b = vb; sel = vs;
        #10;
        if (y !== want) begin
            $display("  %0t ns：a=%b b=%b sel=%b，y=%b，应当是 %b", $time, a, b, sel, y, want);
            bad++;
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/mux2.vcd");
        $dumpvars(0, tb_mux2);
        //    a     b     sel   应当的 y
        check(1'b0, 1'b1, 1'b0, 1'b0);
        check(1'b0, 1'b1, 1'b1, 1'b1);    // 只动 sel
        check(1'b1, 1'b1, 1'b1, 1'b1);
        check(1'b1, 1'b0, 1'b1, 1'b0);
        check(1'b1, 1'b0, 1'b0, 1'b1);    // 只动 sel
        check(1'b0, 1'b0, 1'b0, 1'b0);
        if (bad != 0) begin
            $display("FAIL  mux2：6 组输入里有 %0d 组不对", bad);
            $fatal(1);
        end
        $display("PASS  mux2：6 组输入都对");
        $finish;
    end
endmodule
