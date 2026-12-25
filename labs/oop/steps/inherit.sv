// 继承。同样是通过父类的 handle 去调用，写没写 virtual，走到的是不同的函数。
module tb;
    class txn;
        bit [7:0] data = 8'h77;
        function string plain();           return "txn 的 plain";   endfunction
        virtual function string shape();   return "txn 的 shape";   endfunction
        function string both();            return {plain(), "，", shape()}; endfunction
    endclass

    class corner_txn extends txn;                        // txn 有的它都有，再添几样、改几样
        bit all_one;
        function new(bit all_one);
            super.new();                                 // 先把父类那一部分造好
            this.all_one = all_one;
            data = all_one ? 8'hFF : 8'h00;
        endfunction
        function string plain();           return "corner_txn 的 plain"; endfunction
        virtual function string shape();   return "corner_txn 的 shape"; endfunction
    endclass

    txn        t;
    corner_txn c, back;

    initial begin
        c = new(1);
        $display("c：data = %h，%s，%s", c.data, c.plain(), c.shape());
        t = c;                                           // 子类的对象可以交给父类的 handle
        $display("t：data = %h，%s，%s", t.data, t.plain(), t.shape());
        $display("父类自己写的 both()：%s", t.both());
        if ($cast(back, t) == 0) $fatal(1, "FAIL  转不回去");        // 反过来要当场检查
        t = new;
        if ($cast(back, t) == 0) $display("这个 t 不是 corner_txn，$cast 返回 0");
        if (c.shape() != "corner_txn 的 shape") $fatal(1, "FAIL  inherit");
        $display("PASS  inherit");
        $finish;
    end
endmodule
