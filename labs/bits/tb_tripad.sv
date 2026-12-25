// tripad 的测试台：测试台扮演线那头的器件，用同样的写法接在同一根线上
`timescale 1ns/1ps
module tb_tripad;
    logic out = 1, oe = 0, in;
    logic ext = 0, ext_oe = 0;
    wire  pad;
    int   bad = 0;

    tripad dut (.out(out), .oe(oe), .in(in), .pad(pad));
    assign pad = ext_oe ? ext : 1'bz;               // 外面的器件，也会松手

    task automatic show(input logic my_oe, input logic its_oe, input logic its, input logic want, input string what);
        oe = my_oe; ext_oe = its_oe; ext = its;
        #1;
        $display("  %s   pad = %b，读到 %b", what, pad, in);
        if (pad !== want) bad++;
    endtask

    initial begin
        show(0, 0, 0, 1'bz, "两边都松手          ");
        show(1, 0, 0, 1'b1, "我送 1，对方松手    ");
        show(0, 1, 0, 1'b0, "我松手，对方送 0    ");
        show(1, 1, 1, 1'b1, "两边都送 1          ");
        show(1, 1, 0, 1'bx, "我送 1，对方送 0    ");
        if (bad != 0) begin
            $display("FAIL  tripad：%0d 处不对", bad);
            $fatal(1);
        end
        $display("PASS  tripad");
        $finish;
    end
endmodule
