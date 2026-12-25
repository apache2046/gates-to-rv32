// 练习 latency：量一量每个数据在队列里待了几个周期。
// monitor 每个时钟周期广播一次，所以 write() 每个周期被调用一次。一个数据在第 p 次调用时写入，在第 q 次调用时读出，
// 它就待了 q - p 个周期。全部读完之后，n 是个数，min、max 是最短和最长，total 是总和。

class latency_sub extends uvm_subscriber #(beat_t);
    `uvm_component_utils(latency_sub)
    int n = 0, min = 0, max = 0, total = 0;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void write(beat_t t);
        // 第一件事：写在这里
    endfunction
endclass

class latency_env extends fifo_env;
    `uvm_component_utils(latency_env)
    latency_sub lat;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    // 第二件事：补上 build_phase 和 connect_phase，把 lat 造出来，接到 monitor 的analysis port上。
    // 别忘了 super，不然原来那几件东西就没有了
endclass
