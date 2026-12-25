// hex7seg 的测试台：16 个数字全部核对，把不对的字形报出来
`timescale 1ns/1ps
module tb_hex7seg;
    logic [3:0] hex;
    logic [6:0] seg;
    int         bad = 0;

    hex7seg dut (.hex(hex), .seg(seg));

    // 字形表，按 {g, f, e, d, c, b, a} 写成十六进制
    localparam logic [6:0] FONT [16] = '{
        7'h3F, 7'h06, 7'h5B, 7'h4F, 7'h66, 7'h6D, 7'h7D, 7'h07,
        7'h7F, 7'h6F, 7'h77, 7'h7C, 7'h39, 7'h5E, 7'h79, 7'h71};

    initial begin
        for (int i = 0; i < 16; i++) begin
            hex = i[3:0];
            #10;
            if (seg !== FONT[i]) begin
                if (bad < 4) $display("  hex=%h：seg=%b，和这个数字的字形不符", hex, seg);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  hex7seg：16 个字形里有 %0d 个不对", bad);
            $fatal(1);
        end
        $display("PASS  hex7seg：16 个字形全部正确");
        $finish;
    end
endmodule
