// 测试。运行时用 +UVM_TESTNAME= 选一个：不用重新编译，也不用像上一章那样手写“名字到类”的对照表。
class base_test extends uvm_test;
    `uvm_component_utils(base_test)
    fifo_env env;
    int      n = 1000;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        uvm_report_server s = uvm_report_server::get_server();
        uvm_root          r = uvm_root::get();
        env = fifo_env::type_id::create("env", this);
        void'($value$plusargs("n=%d", n));
        s.set_max_quit_count(3);                 // 数到 3 条 UVM_ERROR 就停
        r.set_timeout((60 * n + 1000) * 10ns);   // 看门狗：电路卡死时不会无限等下去
    endfunction

    virtual task main_phase(uvm_phase phase);
        traffic_vseq    v   = traffic_vseq::type_id::create("v");
        uvm_objection   obj = phase.get_objection();
        v.n       = n;
        v.in_sqr  = env.agt.in_sqr;
        v.out_sqr = env.agt.out_sqr;
        obj.set_drain_time(this, 20ns);          // 放手之后再留 20 ns：最后一笔还在路上
        phase.raise_objection(this);
        v.start(null);
        phase.drop_objection(this);
    endtask
endclass

class corner_test extends base_test;             // 换掉一种零件：item
    `uvm_component_utils(corner_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual function void build_phase(uvm_phase phase);
        super.build_phase(phase);
        fifo_item::type_id::set_type_override(corner_item::get_type());
    endfunction
endclass

class pressure_test extends corner_test;         // 再换掉一种：虚拟 sequence
    `uvm_component_utils(pressure_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual function void build_phase(uvm_phase phase);
        super.build_phase(phase);
        traffic_vseq::type_id::set_type_override(pressure_vseq::get_type());
    endfunction
endclass
