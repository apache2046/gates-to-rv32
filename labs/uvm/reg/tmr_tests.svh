class tmr_base_test extends uvm_test;
    tmr_env env;
    int     n = 1000;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        uvm_report_server s = uvm_report_server::get_server();
        uvm_root          r = uvm_root::get();
        env = tmr_env::type_id::create("env", this);
        void'($value$plusargs("n=%d", n));
        s.set_max_quit_count(3);
        r.set_timeout(10ms);
    endfunction

    virtual task go();                           // 每个测试只写这一个 task
    endtask

    virtual task main_phase(uvm_phase phase);
        uvm_objection obj = phase.get_objection();
        obj.set_drain_time(this, 50ns);
        phase.raise_objection(this);
        go();
        phase.drop_objection(this);
    endtask
endclass

class reset_test extends tmr_base_test;          // UVM 自带的 sequence：读一遍，和复位值比
    `uvm_component_utils(reset_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual task go();
        uvm_reg_hw_reset_seq s = uvm_reg_hw_reset_seq::type_id::create("s");
        s.model = env.regs;
        s.start(null);
    endtask
endclass

class bash_test extends tmr_base_test;           // UVM 自带的 sequence：每一位都写 1 写 0 再读
    `uvm_component_utils(bash_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual task go();
        uvm_reg_bit_bash_seq s = uvm_reg_bit_bash_seq::type_id::create("s");
        s.model = env.regs;
        s.start(null);
    endtask
endclass

class isolate_test extends tmr_base_test;
    `uvm_component_utils(isolate_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual task go();
        isolate_seq s = isolate_seq::type_id::create("s");
        s.regs = env.regs;
        s.start(null);
    endtask
endclass

class event_test extends tmr_base_test;
    `uvm_component_utils(event_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual task go();
        event_seq s = event_seq::type_id::create("s");
        s.regs = env.regs;
        s.start(null);
    endtask
endclass

class race_test extends tmr_base_test;
    `uvm_component_utils(race_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual task go();
        race_seq s = race_seq::type_id::create("s");
        s.start(env.agt.sqr);
    endtask
endclass

class random_test extends tmr_base_test;
    `uvm_component_utils(random_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual task go();
        random_seq s = random_seq::type_id::create("s");
        s.n = n;
        s.start(env.agt.sqr);
    endtask
endclass
