// 练习 copies：这两个 class 都有毛病，毛病都出在 handle 上。找出来，改好。
package copies_pkg;
    class txn;
        rand bit [7:0] data;
        int            id;
    endclass

    // 产生 n 笔 transaction，编号从 0 开始，放进 box
    class generator;
        mailbox #(txn) box;

        function new(mailbox #(txn) box);
            this.box = box;
        endfunction

        task run(int n);
            txn t = new;
            for (int i = 0; i < n; i++) begin
                void'(t.randomize());
                t.id = i;
                box.put(t);
            end
        endtask
    endclass

    // 每看到一笔，回答“这一笔的 data 比上一笔大多少”。第一笔回答 0
    class differ;
        txn last;

        function int step(txn t);
            step = (last == null) ? 0 : int'(t.data) - int'(last.data);
            last = t;
        endfunction
    endclass
endpackage
