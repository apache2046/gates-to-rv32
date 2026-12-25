// 第三步：一棵组件树怎样一起经过各个阶段（phase）。
class talker extends uvm_component;
    `uvm_component_utils(talker)

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    function void say(uvm_phase phase);
        $display("  %4t  %-22s %s", $time, phase.get_name(), get_full_name());
    endfunction

    virtual function void build_phase(uvm_phase phase);
        say(phase);
    endfunction
    virtual function void connect_phase(uvm_phase phase);
        say(phase);
    endfunction
    virtual task run_phase(uvm_phase phase);
        say(phase);
    endtask
    virtual function void check_phase(uvm_phase phase);
        say(phase);
    endfunction
    virtual function void report_phase(uvm_phase phase);
        say(phase);
    endfunction
endclass

class talker_env extends talker;                 // 自己也会说话，还有两个孩子
    `uvm_component_utils(talker_env)
    talker a, b;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        super.build_phase(phase);
        a = talker::type_id::create("a", this);  // 第二个参数是父亲：树就是这样长出来的
        b = talker::type_id::create("b", this);
    endfunction
endclass

class phases_test extends uvm_test;
    `uvm_component_utils(phases_test)
    talker_env env;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        super.build_phase(phase);
        env = talker_env::type_id::create("env", this);
    endfunction

    virtual function void end_of_elaboration_phase(uvm_phase phase);
        uvm_root r = uvm_root::get();
        r.print_topology();                      // 树已经搭好，画出来看看
    endfunction

    virtual task run_phase(uvm_phase phase);
        phase.raise_objection(this);
        #10;
        phase.drop_objection(this);
    endtask
endclass
