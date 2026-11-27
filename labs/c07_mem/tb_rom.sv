`timescale 1ns/1ps
module tb_rom;
    logic [3:0]  addr;
    logic [31:0] data;
    logic [7:0]  ch;
    string       text = "";

    rom #(.WIDTH(32), .DEPTH(16), .FILE("hello.hex")) dut (.*);

    initial begin
        // hello.hex 里每个 32 位字装着 4 个字符，低字节在前
        for (int i = 0; i < 4; i++) begin
            addr = i[3:0]; #1;
            $display("mem[%0d] = %h", addr, data);
            for (int b = 0; b < 4; b++) begin
                ch = data[8*b +: 8];
                if (ch >= 8'h20) text = {text, string'(ch)};
            end
        end
        if (text != "Hello, RV32!") $fatal(1, "读出的是 \"%s\"", text);
        addr = 4'd9; #1;
        if (data !== 32'hxxxx_xxxx) $fatal(1, "文件里没给的单元应当保持 x");
        $display("PASS  rom：读出 \"%s\"", text);
        $finish;
    end
endmodule
