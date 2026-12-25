// 练习 stall 的参考答案

class stall_vseq extends traffic_vseq;
    `uvm_object_utils(stall_vseq)
    function new(string name = "stall_vseq");
        super.new(name);
    endfunction

    virtual task body();
        paced_seq a = paced_seq::type_id::create("a");
        paced_seq b = paced_seq::type_id::create("b");
        a.n = n;  a.max_gap = 0;                 // 写得很快：队列里一直有东西等着
        b.n = n;  b.max_gap = 20;                // 读得很慢：每次最多空 20 个周期
        fork
            a.start(in_sqr, this);
            b.start(out_sqr, this);
        join                                     // 两侧都做完才算完
    endtask
endclass
