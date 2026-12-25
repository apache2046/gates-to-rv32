`timescale 1ns/1ps
// 三种乘法器共用的测试台，编译时用 -DMUL=模块名 选被测的是哪一个。标准答案不用乘法：
//   8 位：65536 对全部试一遍。b 每大 1，积就多一个 a，一路加过去
//   32 位：边界值和随机数。把积除回来，看是不是正好得到 a
`ifndef MUL
`define MUL mul
`endif
`define STR(x) `"x`"

module tb_mul;
    logic [7:0]  a8, b8;
    logic [15:0] p8, want;
    logic [31:0] a32, b32;
    logic [63:0] p32;
    int          wrong8 = 0, wrong32 = 0, tried32 = 0;

    `MUL #(.N(8))  dut8  (.a(a8),  .b(b8),  .p(p8));
    `MUL #(.N(32)) dut32 (.a(a32), .b(b32), .p(p32));

    localparam logic [31:0] CORNERS [6] = '{32'h0000_0001, 32'h0000_0003, 32'h7FFF_FFFF,
                                            32'h8000_0000, 32'hFFFF_FFFF, 32'h5555_5555};

    // b 不为 0 时：积能被 b 整除，商就是 a
    task automatic one32(input logic [31:0] x, input logic [31:0] y);
        a32 = x; b32 = y;
        #1;
        tried32++;
        if (p32 % {32'b0, y} !== 64'd0 || p32 / {32'b0, y} !== {32'b0, x}) begin
            if (wrong32 < 2) $display("  %0d × %0d 得到 %0d", x, y, p32);
            wrong32++;
        end
    endtask

    initial begin
        for (int i = 0; i < 256; i++) begin
            want = 16'd0;
            for (int j = 0; j < 256; j++) begin
                a8 = i[7:0]; b8 = j[7:0];
                #1;
                if (p8 !== want) begin
                    if (wrong8 < 2) $display("  %0d × %0d 得到 %0d，应当是 %0d", a8, b8, p8, want);
                    wrong8++;
                end
                want += {8'd0, a8};
            end
        end
        for (int i = 0; i < 6; i++) for (int j = 0; j < 6; j++) one32(CORNERS[i], CORNERS[j]);
        for (int i = 0; i < 300; i++) one32($urandom, $urandom | 32'd1);

        a8 = 8'd13;  b8 = 8'd11;  #1; $display("  %0d × %0d = %0d", a8, b8, p8);
        a8 = 8'd255; b8 = 8'd255; #1; $display("  %0d × %0d = %0d，要 16 位才装得下", a8, b8, p8);
        if (wrong8 + wrong32 != 0) begin
            $display("FAIL  %s：8 位错 %0d 组，32 位错 %0d 组", `STR(`MUL), wrong8, wrong32);
            $fatal(1);
        end
        $display("PASS  %s：8 位 65536 组，32 位 %0d 组，全部正确", `STR(`MUL), tried32);
        $finish;
    end
endmodule
