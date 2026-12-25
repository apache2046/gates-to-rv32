// alu_plus 的测试台：只测新加的 11 种运算，标准答案按定义一位一位地算（原来的 10 种由 tb_alu 负责）
`timescale 1ns/1ps
module tb_alu_plus;
    logic [31:0] a, b, y, want;
    logic [3:0]  op;
    logic        ext;
    int          bad = 0, total = 0;

    alu_plus dut (.a(a), .b(b), .op(op), .ext(ext), .y(y));

    task automatic expect_y(input logic e, input logic [3:0] o, input logic [31:0] w);
        ext = e; op = o; want = w;
        #1;
        total++;
        if (y !== want) begin
            if (bad < 6) $display("  ext=%b op=%b a=%h b=%h：y=%h，应当是 %h", ext, op, a, b, y, want);
            bad++;
        end
    endtask

    task automatic try_pair(input logic [31:0] va, input logic [31:0] vb);
        int          lead, ones;
        logic [31:0] r;
        a = va; b = vb;
        expect_y(0, 4'b1111, a & ~b);
        expect_y(0, 4'b1110, a | ~b);
        expect_y(0, 4'b1100, ~(a ^ b));
        expect_y(1, 4'd0, $signed(a) < $signed(b) ? a : b);
        expect_y(1, 4'd1, $signed(a) < $signed(b) ? b : a);
        expect_y(1, 4'd2, a < b ? a : b);
        expect_y(1, 4'd3, a < b ? b : a);
        r = a;
        repeat (b % 32) r = {r[30:0], r[31]};
        expect_y(1, 4'd4, r);
        r = a;
        repeat (b % 32) r = {r[0], r[31:1]};
        expect_y(1, 4'd5, r);
        lead = 0;
        while (lead < 32 && !a[31 - lead]) lead++;
        expect_y(1, 4'd6, lead);
        ones = 0;
        for (int i = 0; i < 32; i++) if (a[i]) ones++;
        expect_y(1, 4'd7, ones);
    endtask

    initial begin
        for (int n = 0; n < 33; n++) try_pair(33'h0_FFFF_FFFF >> n, n);          // 每一种前导零、每一种移位量
        try_pair(32'h8000_0000, 32'h7FFF_FFFF);
        try_pair(32'h7FFF_FFFF, 32'h8000_0000);
        repeat (2000) try_pair($urandom, $urandom);
        if (bad != 0) begin
            $display("FAIL  alu_plus：%0d 组里错了 %0d 组", total, bad);
            $fatal(1);
        end
        $display("PASS  alu_plus：%0d 组全部正确", total);
        $finish;
    end
endmodule
