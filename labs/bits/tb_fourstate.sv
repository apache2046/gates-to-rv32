// fourstate 的测试台：输入从“没有赋过值”开始，每 10 ns 让一个变成确定的值
`timescale 1ns/1ps
module tb_fourstate;
    logic a, b, s, en;                  // 声明了，没有赋值：都是 x
    logic y_and, y_or, y_xor, y_mux;
    wire  y_tri;
    int   bad = 0;

    fourstate dut (.a(a), .b(b), .s(s), .en(en),
                   .y_and(y_and), .y_or(y_or), .y_xor(y_xor), .y_mux(y_mux), .y_tri(y_tri));

    // 用 !== 比较：它把 x 和 z 也当成普通的值，对得上就是对得上
    task automatic chk(input string what, input logic got, input logic want);
        if (got !== want) begin
            $display("  第 %0d ns，%s：%b，应当是 %b", $time, what, got, want);
            bad++;
        end
    endtask

    initial begin
        $dumpfile("build/fourstate.vcd");
        $dumpvars(0, tb_fourstate);
        en = 1'b0;
        #10;                                        //  0 – 10 ns：a、b、s 都是 x
        chk("x & x", y_and, 1'bx);
        chk("松手", y_tri, 1'bz);

        a = 1'b0; #10;                              // 10 – 20 ns：a = 0
        chk("0 & x", y_and, 1'b0);
        chk("0 | x", y_or,  1'bx);
        chk("0 ^ x", y_xor, 1'bx);

        a = 1'b1; #10;                              // 20 – 30 ns：a = 1
        chk("1 & x", y_and, 1'bx);
        chk("1 | x", y_or,  1'b1);

        b = 1'b1; #10;                              // 30 – 40 ns：a = 1，b = 1，s 还是 x
        chk("s 是 x，两路都是 1", y_mux, 1'b1);
        chk("1 ^ 1", y_xor, 1'b0);
        b = 1'b0; #10;                              // 40 – 50 ns：a = 1，b = 0
        chk("s 是 x，两路不同", y_mux, 1'bx);
        chk("1 ^ 0", y_xor, 1'b1);

        s = 1'b1; en = 1'b1; #10;                   // 50 – 60 ns：全都确定了
        chk("s = 1 选 a", y_mux, 1'b1);
        chk("放行", y_tri, 1'b1);
        en = 1'b0; #10;                             // 60 – 70 ns：又松手
        chk("松手", y_tri, 1'bz);

        if (bad != 0) begin
            $display("FAIL  fourstate：%0d 处不对", bad);
            $fatal(1);
        end
        $display("PASS  fourstate");
        $finish;
    end
endmodule
