// 检查练习 pmpmatch。先考一张小内核真的会用的表，再用随机的规则和地址，和下面的参考模型比。
// 参考模型不用掩码：老老实实算出每条规则从哪个字节到哪个字节（64 位），再看地址在不在里面。
`timescale 1ns / 1ps
module tb_pmpmatch;
    localparam int N = 4;
    logic [N-1:0][7:0]  cfg;
    logic [N-1:0][31:0] addr;
    logic [31:0]        a;
    logic               r, w, x, m_mode, ok;
    pmpmatch #(.N(N)) dut (.*);

    int unsigned seen_kind [4];                 // 每种匹配方式真的说了算几次
    int unsigned seen_ok, seen_no;

    function automatic logic model();
        logic [63:0] lo, hi;                                                    // 第 i 条规则管的范围：[lo, hi)
        logic [31:0] p, below;
        logic [7:0]  c;
        int          ones;
        below = 0;
        for (int i = 0; i < N; i++) begin
            c  = cfg[i];
            p  = addr[i];
            lo = {30'd0, p, 2'b00};
            hi = lo;                                                            // OFF：空的
            if (c[4:3] == 2'd1) lo = {30'd0, below, 2'b00};
            if (c[4:3] == 2'd2) hi = lo + 4;
            if (c[4:3] == 2'd3) begin
                ones = 0;
                while (ones < 32 && p[ones]) ones++;
                hi = 64'd8 << ones;                                             // 先算大小
                lo = lo / hi * hi;                                              // 再按大小对齐
                hi = lo + hi;
            end
            below = p;
            if ({32'd0, a} >= lo && {32'd0, a} < hi) begin
                seen_kind[c[4:3]]++;
                if (m_mode && !c[7]) return 1'b1;
                return r ? c[0] : w ? c[1] : c[2];
            end
        end
        return m_mode;
    endfunction

    task automatic check(input string what);
        logic  want;
        string kind;
        want = model();
        kind = "取指";
        if (r) kind = "取数";
        if (w) kind = "存数";
        #1;
        if (want) seen_ok++; else seen_no++;
        if (ok !== want) begin
            $display("  规则（cfg addr）：%h %h   %h %h   %h %h   %h %h", cfg[0], addr[0], cfg[1], addr[1], cfg[2], addr[2], cfg[3], addr[3]);
            $display("FAIL  pmpmatch：%s：%s 态%s 0x%h，答复 %b，应当是 %b", what, m_mode ? "M" : "U", kind, a, ok, want);
            $fatal(1);
        end
    endtask

    task automatic access(input logic [2:0] rwx, input logic m, input logic [31:0] at, input logic want, input string what);
        {r, w, x} = rwx;
        m_mode = m;
        a = at;
        if (model() !== want) $fatal(1, "参考模型自己错了：%s", what);
        check(what);
    endtask

    localparam logic [2:0] R = 3'b100, W = 3'b010, X = 3'b001;

    initial begin
        // 一个 U 态任务该看到的世界：代码只读可执行，自己的栈 1 KiB 可读写，别的都不许
        cfg  = {8'h00, 8'h1b, 8'h0d, 8'h00};                                    // 从右往左：0 关着，1 TOR R+X，2 NAPOT R+W
        addr = {32'd0, 32'h8001_0000 >> 2 | 32'h7f, 32'h8000_4000 >> 2, 32'h8000_0000 >> 2};
        access(X, 0, 32'h8000_0000, 1, "代码的第一条指令");
        access(R, 0, 32'h8000_3ffc, 1, "代码段的最后一个字");
        access(X, 0, 32'h8000_4000, 0, "代码段刚过去");
        access(W, 0, 32'h8000_0100, 0, "改自己的代码");
        access(W, 0, 32'h8001_0000, 1, "栈的最低处");
        access(W, 0, 32'h8001_03ff, 1, "栈的最后一个字节");
        access(W, 0, 32'h8001_0400, 0, "栈的外面");
        access(X, 0, 32'h8001_0000, 0, "在栈上执行指令");
        access(W, 0, 32'h1000_0000, 0, "自己去写串口");
        access(W, 1, 32'h1000_0000, 1, "内核写串口");
        access(W, 1, 32'h8000_0100, 1, "内核改代码：L 是 0，规则不管 M 态");
        cfg[1][7] = 1;
        access(W, 1, 32'h8000_0100, 0, "同一条规则锁上以后");
        cfg  = {8'h00, 8'h00, 8'h1b, 8'h10};                                    // 0 号：4 个字节，什么也不许；1 号：1 KiB 可读写
        addr = {32'd0, 32'd0, 32'h8001_0000 >> 2 | 32'h7f, 32'h8001_0000 >> 2};
        access(W, 0, 32'h8001_0000, 0, "栈底留 4 个字节不许碰，编号小的说了算");
        access(W, 0, 32'h8001_0004, 1, "再往上就可以");
        cfg  = '0;
        access(R, 0, 32'h8000_0000, 0, "规则全关着，U 态什么也不能碰");
        cfg  = {8'h00, 8'h00, 8'h00, 8'h1f};
        addr = {32'd0, 32'd0, 32'd0, 32'hffff_ffff};
        access(X, 0, 32'h1234_5678, 1, "NAPOT 全是 1：管整个地址空间");

        for (int n = 0; n < 200000; n++) begin
            for (int i = 0; i < N; i++) begin
                cfg[i]  = 8'($urandom);
                addr[i] = 32'h2000_0000 + 32'($urandom_range(63));              // 都挤在一小块里，才容易碰上
                if ($urandom_range(3) == 0) addr[i] |= (32'd1 << $urandom_range(7)) - 1;
                if ($urandom_range(99) == 0) addr[i] = $urandom;
            end
            a = 32'h8000_0000 + 32'($urandom_range(300));
            {r, w, x} = 3'b001 << $urandom_range(2);
            m_mode = $urandom_range(3) == 0;
            check("随机");
        end
        if (seen_kind[1] < 1000 || seen_kind[2] < 1000 || seen_kind[3] < 1000 || seen_ok < 1000 || seen_no < 1000)
            $fatal(1, "随机测试没有覆盖到各种情形");
        $display("  %0d 次访问：TOR 说了算 %0d 次，NA4 %0d 次，NAPOT %0d 次；放行 %0d 次，拒绝 %0d 次",
                 seen_ok + seen_no, seen_kind[1], seen_kind[2], seen_kind[3], seen_ok, seen_no);
        $display("PASS  pmpmatch");
        $finish;
    end
endmodule
