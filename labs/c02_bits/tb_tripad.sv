// 一根线，两头各有一个三态驱动器：被测模块，和测试台扮演的“外面的器件”。
`timescale 1ns/1ps
module tb_tripad;
    logic out, oe, in;
    logic ext, ext_oe;
    wire  pad;

    tripad dut (.*);
    assign pad = ext_oe ? ext : 1'bz;           // 外面的驱动器，接在同一根线上

    task automatic show(input string what);
        #1;
        $display("%s：pad = %b，读回来 in = %b", what, pad, in);
    endtask

    initial begin
        out = 1'b1; ext = 1'b0;
        {oe, ext_oe} = 2'b00;  show("两边都松手                ");
        {oe, ext_oe} = 2'b10;  show("自己驱动（out = 1）       ");
        {oe, ext_oe} = 2'b01;  show("外面驱动（ext = 0）       ");
        if (in !== 1'b0) $fatal(1, "tb_tripad：读回来的值不对");
        ext = 1'b1;
        {oe, ext_oe} = 2'b11;  show("两边都驱动，都是 1        ");
        ext = 1'b0;
        {oe, ext_oe} = 2'b11;  show("两边都驱动，一个 1 一个 0 ");
        if (pad !== 1'bx) $fatal(1, "tb_tripad：两个驱动器打架时应当是 x");
        $display("PASS  tripad");
        $finish;
    end
endmodule
