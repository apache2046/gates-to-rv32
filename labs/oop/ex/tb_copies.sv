// 练习 copies 的 testbench
module tb_copies;
    import copies_pkg::*;
    mailbox #(txn) box = new;
    generator      g;
    differ         d;
    txn            t;
    txn            got [$];
    int            r;

    initial begin
        g = new(box);
        g.run(8);
        while (box.try_get(t) != 0) got.push_back(t);
        if (got.size() != 8) begin $display("FAIL  copies：应有 8 笔，得到 %0d 笔", got.size()); $fatal(1, "没有通过"); end
        foreach (got[i])
            if (got[i].id != i) begin
                $display("FAIL  copies：generator 放进去的第 %0d 笔，取出来编号是 %0d", i, got[i].id);
                $fatal(1, "没有通过");
            end
        d = new;
        t = new;
        t.data = 8'd10; r = d.step(t);
        if (r != 0) begin $display("FAIL  copies：第一笔应当回答 0"); $fatal(1, "没有通过"); end
        t.data = 8'd25; r = d.step(t);           // testbench 反复使用同一个对象，这是允许的
        if (r != 15) begin $display("FAIL  copies：differ 从 10 到 25 应当回答 15，得到 %0d", r); $fatal(1, "没有通过"); end
        t.data = 8'd5;  r = d.step(t);
        if (r != -20) begin $display("FAIL  copies：differ 从 25 到 5 应当回答 -20，得到 %0d", r); $fatal(1, "没有通过"); end
        $display("PASS  copies");
        $finish;
    end
endmodule
