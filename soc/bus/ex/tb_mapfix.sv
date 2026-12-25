// 练习 mapfix 的测试台：每一段的头、尾、头前面一个字、尾后面一个字，再加上几个远处的地址
`timescale 1ns/1ps
module tb_mapfix;
    logic [31:0] addr;
    logic [3:0]  sel;
    logic        none;
    mapfix dut (.*);

    function automatic string name(input logic [3:0] s);
        string n;
        n = "";
        if (s[0]) n = {n, " ROM"};
        if (s[1]) n = {n, " UART"};
        if (s[2]) n = {n, " SPI"};
        if (s[3]) n = {n, " RAM"};
        if (s == 4'd0) n = " 没有人";
        name = n;
    endfunction
    task automatic check(input logic [31:0] a, input logic [3:0] want);
        addr = a;
        #1;
        if (sel !== want || none !== (want == 4'd0))
            $fatal(1, "FAIL  mapfix：0x%h 应当归%s，现在选中的是%s", a, name(want), name(sel));
    endtask

    initial begin
        check(32'h0000_0000, 4'b0001);   check(32'h0000_1000, 4'b0001);   check(32'h0000_3ffc, 4'b0001);   check(32'h0000_4000, 4'b0000);
        check(32'h0fff_fffc, 4'b0000);
        check(32'h1000_0000, 4'b0010);   check(32'h1000_0ffc, 4'b0010);
        check(32'h1000_1000, 4'b0100);   check(32'h1000_1ffc, 4'b0100);   check(32'h1000_2000, 4'b0000);
        check(32'h7fff_fffc, 4'b0000);
        check(32'h8000_0000, 4'b1000);   check(32'h8000_fffc, 4'b1000);   check(32'h8001_0000, 4'b0000);   check(32'h8fff_fffc, 4'b0000);
        check(32'hffff_fffc, 4'b0000);
        $display("PASS  mapfix");
        $finish;
    end
endmodule
