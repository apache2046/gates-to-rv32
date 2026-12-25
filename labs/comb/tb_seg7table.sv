// 打印 hex7seg 的整张译码表，供网页里的数码管部件使用（make seg7table）
`timescale 1ns/1ps
module tb_seg7table;
    logic [3:0] hex;
    logic [6:0] seg;

    hex7seg dut (.hex(hex), .seg(seg));

    initial begin
        for (int i = 0; i < 16; i++) begin
            hex = i[3:0];
            #1;
            $display("S %h %b", hex, seg);
        end
        $finish;
    end
endmodule
