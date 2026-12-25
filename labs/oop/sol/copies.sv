// 练习 copies 的参考答案
package copies_pkg;
    class txn;
        rand bit [7:0] data;
        int            id;
    endclass

    class generator;
        mailbox #(txn) box;

        function new(mailbox #(txn) box);
            this.box = box;
        endfunction

        task run(int n);
            txn t;
            for (int i = 0; i < n; i++) begin
                t = new;                         // 每一笔都要有自己的对象
                void'(t.randomize());
                t.id = i;
                box.put(t);
            end
        endtask
    endclass

    class differ;
        txn last;

        function int step(txn t);
            step = (last == null) ? 0 : int'(t.data) - int'(last.data);
            last = new t;                        // 存一份拷贝：别人之后怎么改 t，都影响不到它
        endfunction
    endclass
endpackage
