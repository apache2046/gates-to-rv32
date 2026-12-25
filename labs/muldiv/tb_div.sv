`timescale 1ns/1ps
// 三种除法器共用的测试台，编译时用 -DDIV=模块名 选被测的是哪一个。
// 不另算一遍商，只验两件事：商 × 除数 + 余数 = 被除数，余数 < 除数。满足这两条的商和余数只有一对
`ifndef DIV
`define DIV div
`endif
`define STR(x) `"x`"

module tb_div;
    logic [7:0]  a8, b8, q8, r8;
    logic [31:0] a32, b32, q32, r32;
    int          wrong8 = 0, wrong32 = 0, tried32 = 0;

    `DIV #(.N(8))  dut8  (.a(a8),  .b(b8),  .q(q8),  .r(r8));
    `DIV #(.N(32)) dut32 (.a(a32), .b(b32), .q(q32), .r(r32));

    task automatic one32(input logic [31:0] x, input logic [31:0] y);
        a32 = x; b32 = y;
        #1;
        tried32++;
        if ({32'b0, q32} * {32'b0, b32} + {32'b0, r32} !== {32'b0, a32} || r32 >= b32) begin
            if (wrong32 < 2) $display("  %0d ÷ %0d 得到 %0d 余 %0d", a32, b32, q32, r32);
            wrong32++;
        end
    endtask

    initial begin
        for (int i = 0; i < 256; i++)
            for (int j = 1; j < 256; j++) begin
                a8 = i[7:0]; b8 = j[7:0];
                #1;
                if ({8'b0, q8} * {8'b0, b8} + {8'b0, r8} !== {8'b0, a8} || r8 >= b8) begin
                    if (wrong8 < 2) $display("  %0d ÷ %0d 得到 %0d 余 %0d", a8, b8, q8, r8);
                    wrong8++;
                end
            end
        one32(32'hFFFF_FFFF, 32'd1);
        one32(32'hFFFF_FFFF, 32'hFFFF_FFFF);
        one32(32'h8000_0000, 32'hFFFF_FFFF);
        // 除数的位数也要随机：两个数都均匀随机的话，商几乎总是个位数，高位的电路根本没有测到
        for (int i = 0; i < 500; i++) one32($urandom, ($urandom >> ($urandom % 32)) | 32'd1);

        a8 = 8'd200; b8 = 8'd7; #1; $display("  %0d ÷ %0d = %0d 余 %0d", a8, b8, q8, r8);
        a8 = 8'd200; b8 = 8'd0; #1; $display("  %0d ÷ %0d = %b 余 %b", a8, b8, q8, r8);
        if (wrong8 + wrong32 != 0) begin
            $display("FAIL  %s：8 位错 %0d 组，32 位错 %0d 组", `STR(`DIV), wrong8, wrong32);
            $fatal(1);
        end
        $display("PASS  %s：8 位 65280 组，32 位 %0d 组，全部正确", `STR(`DIV), tried32);
        $finish;
    end
endmodule
