// 练习 latency 的参考答案

class latency_sub extends uvm_subscriber #(beat_t);
    `uvm_component_utils(latency_sub)
    int n = 0, min = 0, max = 0, total = 0;
    int now = 0;                                 // 第几次调用，也就是第几个周期
    int born [$];                                // 还在队列里的数据，各是哪个周期写入的

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void write(beat_t t);
        int stay;
        if (t.out_valid && t.out_ready) begin
            stay = now - born.pop_front();
            n++;
            total += stay;
            if (n == 1 || stay < min) min = stay;
            if (stay > max)           max = stay;
        end
        if (t.in_valid && t.in_ready) born.push_back(now);
        now++;
    endfunction
endclass

class latency_env extends fifo_env;
    `uvm_component_utils(latency_env)
    latency_sub lat;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        super.build_phase(phase);
        lat = latency_sub::type_id::create("lat", this);
    endfunction

    virtual function void connect_phase(uvm_phase phase);
        super.connect_phase(phase);
        agt.mon.ap.connect(lat.analysis_export);
    endfunction
endclass
