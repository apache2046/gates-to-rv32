// 产生 n 笔 transaction，交给 driver。每过一段换一个场景。
class generator;
    txn            blueprint;                    // 蓝图：换一张蓝图，产生的东西就变了
    scene          sc;
    mailbox #(txn) todo;
    int            n;

    function new(mailbox #(txn) todo, int n);
        this.todo = todo;
        this.n    = n;
        blueprint = new;
        sc        = new;
    endfunction

    task run();
        int left = 0;
        repeat (n) begin
            if (left == 0) begin
                if (sc.randomize() == 0) $fatal(1, "FAIL  场景的约束没有解");
                left = sc.len;
                blueprint.max_gap = sc.max_gap;
            end
            left--;
            void'(blueprint.randomize());
            todo.put(blueprint.copy());          // 放进去的必须是新对象，不能是蓝图本身
        end
    endtask
endclass
