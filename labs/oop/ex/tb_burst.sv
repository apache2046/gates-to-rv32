// 练习 burst 的 testbench：抽 400 次，逐条检查规矩，再看分布。
module tb_burst;
    import burst_pkg::*;
    burst b;
    int   n [32];
    int   single = 0, touch_end = 0, writes = 0;

    function automatic void no(string why);
        $display("FAIL  burst：%s（addr=%h len=%0d write=%b）", why, b.addr, b.len, b.write);
        $fatal(1, "没有通过");
    endfunction

    initial begin
        b = new;
        repeat (400) begin
            if (b.randomize() == 0)                        no("randomize() 返回 0，约束互相矛盾");
            if (b.addr[1:0] != 2'b00)                      no("addr 不是 4 的倍数");
            if (b.len < 1 || b.len > 16)                   no("len 不在 1 到 16 之间");
            if (int'(b.addr[7:0]) + 4 * int'(b.len) > 256) no("跨过了 256 字节的块");
            if (b.write && b.len > 8)                      no("写的时候 len 超过了 8");
            n[b.len]++;
            single    += int'(b.len == 1);
            writes    += int'(b.write);
            touch_end += int'(int'(b.addr[7:0]) + 4 * int'(b.len) == 256);
        end
        $display("400 次：len 为 1 的 %0d 次，写 %0d 次，正好用到块末尾的 %0d 次", single, writes, touch_end);
        for (int i = 1; i <= 16; i++)
            if (n[i] == 0) begin $display("FAIL  burst：len = %0d 从来没出现过", i); $fatal(1, "没有通过"); end
        if (single < 130 || single > 270) begin
            $display("FAIL  burst：只传 1 个的应当约占一半");
            $fatal(1, "没有通过");
        end
        if (writes < 40)    begin $display("FAIL  burst：写的次数太少");       $fatal(1, "没有通过"); end
        if (touch_end == 0) begin $display("FAIL  burst：从来没用到块的末尾"); $fatal(1, "没有通过"); end
        $display("PASS  burst");
        $finish;
    end
endmodule
