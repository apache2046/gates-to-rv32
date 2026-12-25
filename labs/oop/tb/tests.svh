// 测试：同一个 env，换几个旋钮就是另一个测试。命令行 +test=名字 选择。
class base_test;
    env e;

    virtual function void tune();                // 默认什么都不改
    endfunction

    virtual task run(virtual fifo_if vif, string name, int n);
        e = new(vif, n);
        tune();
        e.run();
        e.report(name);
        if (e.sb.errors != 0) $fatal(1, "FAIL  %s", name);
        $display("PASS  %s", name);
    endtask
endclass

class talk_test extends base_test;               // 换一张蓝图：每产生一笔就说一声
    virtual function void tune();
        talk_txn c = new;
        e.gen_in.blueprint = c;
    endfunction
endclass

class corner_test extends base_test;             // 再换一张：数据专挑 00 和 FF
    virtual function void tune();
        corner_txn c = new;
        e.gen_in.blueprint = c;
    endfunction
endclass
