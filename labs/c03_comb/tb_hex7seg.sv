`timescale 1ns/1ps
module tb_hex7seg;
    logic [3:0] hex;
    logic [6:0] seg;
    int         errors = 0;

    hex7seg dut (.*);

    // 字形表：每个数字该亮哪几段（a 是最低位）
    localparam logic [6:0] FONT [16] = '{
        7'h3F, 7'h06, 7'h5B, 7'h4F, 7'h66, 7'h6D, 7'h7D, 7'h07,
        7'h7F, 7'h6F, 7'h77, 7'h7C, 7'h39, 7'h5E, 7'h79, 7'h71};

    initial begin
        for (int i = 0; i < 16; i++) begin
            hex = i[3:0]; #10;
            if (seg !== FONT[i]) begin
                if (errors < 4) $display("FAIL  hex=%h  seg=%b，期望 %b", hex, seg, FONT[i]);
                errors++;
            end
        end
        if (errors != 0) $fatal(1, "hex7seg：%0d 个字形不对", errors);
        $display("PASS  hex7seg：16 个字形全部正确");
        $finish;
    end
endmodule
