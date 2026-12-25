// 练习 incr 的 testbench：把你的子类交给 generator 当蓝图，看它产生了什么。
`timescale 1ns/1ps
module tb_incr;
    import fifo_pkg::*;
    import incr_pkg::*;

    mailbox #(txn) box = new;
    generator      g;
    incr_txn       mine;
    txn            t;
    int            n = 0;
    bit [31:0]     gaps = 0;                     // 出现过哪些间隔

    task automatic no(input string why);
        $display("FAIL  incr：%s", why);
        $fatal(1, "没有通过");
    endtask

    initial begin
        g           = new(box, 300);
        mine        = new;
        g.blueprint = mine;
        g.run();
        while (box.try_get(t) != 0) begin
            if (n < 4)  $display("第 %0d 笔：%s", n, t.str());
            if (t.data != 8'(n)) no($sformatf("第 %0d 笔应当是 %h，得到 %h", n, 8'(n), t.data));
            gaps[t.gap] = 1'b1;
            n++;
        end
        if (n != 300)               no($sformatf("应有 300 笔，得到 %0d 笔", n));
        if ($countones(gaps) < 4)   no("间隔不随机了：是不是把父类的 post_randomize 也换掉了？");
        $display("PASS  incr");
        $finish;
    end
endmodule
