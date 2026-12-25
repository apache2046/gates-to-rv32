// 把 ROM 里的前 4 个字逐字节取出来，拼回那句话
`timescale 1ns/1ps
module tb_rom;
    logic [3:0]  addr;
    logic [31:0] data;
    logic [7:0]  ch;
    string       text = "";

    rom #(.WIDTH(32), .DEPTH(16), .FILE("hello.hex")) dut (.*);

    initial begin
        $dumpfile("build/rom.vcd");
        $dumpvars(0, tb_rom);
        for (int i = 0; i < 4; i++) begin
            addr = 4'(i);
            #1 $display("mem[%0d] = %h", addr, data);
            for (int b = 0; b < 4; b++) begin
                ch = data[8*b +: 8];                    // 第 b 个字节：b = 0 是最低的 8 位
                if (ch >= 8'h20) text = {text, string'(ch)};
            end
        end
        if (text != "Hello, RV32!") $fatal(1, "拼出来的是 \"%s\"", text);
        addr = 4'd9;
        #1 if (data !== 32'hxxxx_xxxx) $fatal(1, "文件里没有给的单元应当是 x，得到 %h", data);
        $display("PASS  rom：拼出 \"%s\"", text);
        $finish;
    end
endmodule
