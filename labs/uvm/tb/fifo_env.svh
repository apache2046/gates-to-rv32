// scoreboard、覆盖率和 env。两个听众都接在 monitor 的同一个analysis port上，互不知道对方。

class fifo_scoreboard extends uvm_scoreboard;
    `uvm_component_utils(fifo_scoreboard)
    uvm_analysis_imp #(beat_t, fifo_scoreboard) imp;
    bit [7:0]                                   want [$];        // 参考模型：一个队列
    int                                         matched = 0;

    function new(string name, uvm_component parent);
        super.new(name, parent);
        imp = new("imp", this);
    endfunction

    virtual function void write(beat_t b);       // monitor 每广播一次，这里就被调用一次
        if (b.out_valid && b.out_ready) begin
            if (want.size() == 0)
                `uvm_error("SB", $sformatf("第 %0d 次读出 %h，可是写进去的已经全读完了", matched + 1, b.out_data))
            else if (b.out_data != want[0])
                `uvm_error("SB", $sformatf("第 %0d 次读出 %h，应为 %h", matched + 1, b.out_data, want[0]))
            else
                matched++;
            if (want.size() != 0) void'(want.pop_front());
        end
        if (b.in_valid && b.in_ready) want.push_back(b.in_data);
    endfunction

    virtual function void check_phase(uvm_phase phase);          // 没有错误报告，不等于测过了
        if (matched == 0)     `uvm_error("SB", "一笔都没有比对过")
        if (want.size() != 0) `uvm_error("SB", $sformatf("还有 %0d 个写进去了，没有读出来", want.size()))
    endfunction
endclass

class fifo_cov extends uvm_subscriber #(beat_t);
    `uvm_component_utils(fifo_cov)
    coverage c;                                  // 上一章的覆盖组，原样拿来用

    function new(string name, uvm_component parent);
        super.new(name, parent);
        c = new;
    endfunction

    virtual function void write(beat_t t);
        c.sample(t.in_valid, t.in_ready, t.in_data, t.out_valid, t.out_ready);
    endfunction
endclass

class fifo_env extends uvm_env;
    `uvm_component_utils(fifo_env)
    fifo_agent      agt;
    fifo_scoreboard sb;
    fifo_cov        cov;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        agt = fifo_agent::type_id::create("agt", this);
        sb  = fifo_scoreboard::type_id::create("sb", this);
        cov = fifo_cov::type_id::create("cov", this);
    endfunction

    virtual function void connect_phase(uvm_phase phase);
        agt.mon.ap.connect(sb.imp);
        agt.mon.ap.connect(cov.analysis_export);
    endfunction

    virtual function void report_phase(uvm_phase phase);
        `uvm_info("ENV", $sformatf("对上 %0d 笔，功能覆盖 %0.1f%%", sb.matched, cov.c.pct()), UVM_LOW)
    endfunction
endclass
