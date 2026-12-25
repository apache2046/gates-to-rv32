// 练习 stall：写一段虚拟 sequence，60 笔之内抓住错误 F（队首的数据 12 个周期没人取，就被当作没人要，扔掉了）。
// n、in_sqr、out_sqr 是从 traffic_vseq 继承来的，已经接好；paced_seq 可以直接拿来用：
//     送 n 笔，每一笔之前随机空 0 到 max_gap 个周期。
// 要求：写入和读出都正好 n 笔；正确的 FIFO 必须通过。

class stall_vseq extends traffic_vseq;
    `uvm_object_utils(stall_vseq)
    function new(string name = "stall_vseq");
        super.new(name);
    endfunction

    virtual task body();
        // 现在什么都不做。在这里安排两侧各跑什么
    endtask
endclass
