// 第五步：rand 和约束。每种约束抽 8 次，看看抽到了什么。
module tb;
    class packet;
        rand bit [7:0] len;
        rand bit [7:0] addr;
        rand bit       write;
        bit [7:0]      sum;
        constraint c_len  { len inside {[1:4], 8, 16}; }
        constraint c_addr { addr % 4 == 0; addr + len <= 64; }       // 变量之间的关系
        constraint c_wr   { write -> len <= 4; }                     // 蕴含：写的时候要短
        constraint c_soft { soft addr >= 32; }                       // 软约束：可以被推翻
        function void post_randomize();                              // 求解完自动调用
            sum = len + addr;
        endfunction
    endclass

    packet p;
    int    bad = 0;

    function void show(string title);
        $write("%s", title);
        repeat (8) begin
            if (p.randomize() == 0) bad++;
            $write("  %0d@%0d%s", p.len, p.addr, p.write ? "w" : "r");
            if (p.addr % 4 != 0 || p.addr + p.len > 64 || (p.write && p.len > 4)) bad++;
            if (p.sum != 8'(p.len + p.addr)) bad++;
        end
        $display("");
    endfunction

    initial begin
        p = new;
        show("全部约束        ：");
        p.c_wr.constraint_mode(0);                       // 关掉一条约束
        p.c_wr.constraint_mode(1);
        p.write = 1'b1;
        p.write.rand_mode(0);                            // 固定一个变量，其余照样随机
        show("固定 write = 1  ：");
        p.write.rand_mode(1);
        $write("临时加一条 with ：");
        repeat (8) begin
            if (p.randomize() with { addr < 16; len == 8; } == 0) bad++;     // 软约束让路
            $write("  %0d@%0d%s", p.len, p.addr, p.write ? "w" : "r");
            if (p.addr >= 16 || p.len != 8) bad++;
        end
        $display("");
        p.len = 8'd99;
        if (p.randomize() with { len > 20; } == 0)
            $display("互相矛盾：randomize() 返回 0，len 保持原来的 %0d", p.len);
        else bad++;
        if (p.len != 8'd99 || bad != 0) $fatal(1, "FAIL  rand：%0d 处不对", bad);
        $display("PASS  rand");
        $finish;
    end
endmodule
