// 变量里装的是 handle，不是对象本身。
//   make step-handle                几种写法各会怎样
//   make step-handle PLUS=+null     忘了 new 就去用
module tb;
    class txn;
        bit [7:0] data;
    endclass

    txn a, b, t;
    txn q [$];
    int same = 0, right = 0;

    initial begin
        if ($test$plusargs("null") != 0) $display("t.data = %h", t.data);        // t 还是 null

        a = new;
        a.data = 8'h11;
        b = a;                                           // 复制的是 handle：两个变量，一个对象
        b.data = 8'h22;
        $display("b = a      改了 b，a 也变成 %h", a.data);
        b = new a;                                       // 复制对象：从此各管各的
        $display("b = new a  内容都是 %h 和 %h，a == b 却是 %b", a.data, b.data, a == b);
        b.data = 8'h33;
        $display("           改了 b，a 还是 %h", a.data);

        t = new;                                         // 只 new 一次，放进去四次
        for (int i = 0; i < 4; i++) begin
            t.data = 8'(i);
            q.push_back(t);
        end
        $write("只 new 一次：");
        foreach (q[i]) begin $write(" %h", q[i].data); same += int'(q[i].data == 8'h03); end
        $display("");

        q.delete();
        for (int i = 0; i < 4; i++) begin
            t = new;                                     // 每一笔都是新的
            t.data = 8'(i);
            q.push_back(t);
        end
        $write("每次都 new：");
        foreach (q[i]) begin $write(" %h", q[i].data); right += int'(q[i].data == 8'(i)); end
        $display("");
        if (a.data != 8'h22 || same != 4 || right != 4) $fatal(1, "FAIL  handle");
        $display("PASS  handle");
        $finish;
    end
endmodule
