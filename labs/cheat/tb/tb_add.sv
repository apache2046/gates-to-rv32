// 加法器：窄的把输入全部试一遍，32 位的随机试再加上容易出错的边角。答案用 64 位整数另算
`timescale 1ns/1ps
module tb_add;
    int errors = 0, checks = 0;

    task automatic check(input string what, input logic [63:0] got, input logic [63:0] want);
        checks++;
        if (got !== want) begin
            errors++;
            if (errors <= 10) $display("FAIL  %s：得到 %h，应当是 %h", what, got, want);
        end
    endtask

    logic [3:0] r_a, r_b, r_s; logic r_ci, r_co;
    add_rca #(.N(4)) u_rca (.a(r_a), .b(r_b), .cin(r_ci), .s(r_s), .cout(r_co));

    logic [7:0] k_a, k_b, k_s; logic k_ci, k_co;
    add_ks #(.W(8)) u_ks8 (.a(k_a), .b(k_b), .cin(k_ci), .s(k_s), .cout(k_co));

    logic [31:0] a, b, s, y; logic ci, co, sub, zero, neg, carry, ovf;
    add_ks #(.W(32)) u_ks32 (.a, .b, .cin(ci), .s, .cout(co));
    addsub #(.W(32)) u_as (.a, .b, .sub, .y, .zero, .neg, .carry, .ovf);

    logic [15:0] cx, cy, cz, cs, cc;
    csa #(.W(16)) u_csa (.x(cx), .y(cy), .z(cz), .s(cs), .c(cc));

    longint ua, ub, sa, sb, w, full;
    logic [31:0] corner [8] = '{
        32'h0000_0000, 32'h0000_0001, 32'hFFFF_FFFF, 32'h8000_0000,
        32'h7FFF_FFFF, 32'h5555_5555, 32'hAAAA_AAAA, 32'h0000_FFFF};

    task automatic one32(input logic [31:0] va, input logic [31:0] vb, input logic vc);
        a = va; b = vb; ci = vc; sub = vc;
        #1;
        ua = longint'({32'b0, va}); ub = longint'({32'b0, vb});
        sa = longint'($signed(va)); sb = longint'($signed(vb));
        w  = ua + ub + (vc ? 1 : 0);
        check("add_ks 32 位的和",   s,  w & 64'hFFFF_FFFF);
        check("add_ks 32 位的进位", co, w >> 32);
        full = vc ? sa - sb : sa + sb;                                  // 有符号的真实结果
        check("addsub 结果", y, full & 64'hFFFF_FFFF);
        check("addsub 零",   zero, (full & 64'hFFFF_FFFF) == 0);
        check("addsub 负",   neg, (full >> 31) & 1);
        check("addsub 进位", carry, vc ? ua >= ub : ua + ub > 64'hFFFF_FFFF);
        check("addsub 溢出", ovf, full > 64'sd2147483647 || full < -64'sd2147483648);
    endtask

    initial begin
        for (int i = 0; i < 512; i++) begin
            {r_ci, r_a, r_b} = 9'(i); #1;
            check("add_rca", {r_co, r_s}, int'(r_a) + int'(r_b) + int'(r_ci));
        end
        for (int i = 0; i < 131072; i++) begin
            {k_ci, k_a, k_b} = 17'(i); #1;
            check("add_ks 8 位", {k_co, k_s}, int'(k_a) + int'(k_b) + int'(k_ci));
        end
        for (int i = 0; i < 8; i++) for (int j = 0; j < 8; j++) begin
            one32(corner[i], corner[j], 1'b0);
            one32(corner[i], corner[j], 1'b1);
        end
        for (int t = 0; t < 5000; t++) one32($urandom, $urandom, 1'($urandom));
        for (int t = 0; t < 2000; t++) begin
            {cx, cy, cz} = 48'({$urandom, $urandom}); #1;
            check("csa", {16'(cs + cc)}, {16'(int'(cx) + int'(cy) + int'(cz))});
        end

        if (errors != 0) begin $display("FAIL  tb_add：%0d 处不符", errors); $fatal(1); end
        $display("PASS  tb_add：四种加法器，核对 %0d 次；8 位的 add_ks 试遍了 131072 种输入", checks);
        $finish;
    end
endmodule
