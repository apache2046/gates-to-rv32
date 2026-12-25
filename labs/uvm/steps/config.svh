// 第五步：配置数据库。上层放进去，下层凭名字取；路径写错了，不会报错，只是取不到。
class worker extends uvm_component;
    `uvm_component_utils(worker)
    virtual wire_if vif;
    int             speed = 1;                   // 没人配置就用默认值

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        if (!uvm_config_db #(virtual wire_if)::get(this, "", "vif", vif))
            `uvm_fatal("CFG", "没有拿到 vif：查一查 set 时写的路径")
        void'(uvm_config_db #(int)::get(this, "", "speed", speed));
    endfunction

    virtual task run_phase(uvm_phase phase);
        @(posedge vif.clk);
        `uvm_info("CFG", $sformatf("speed = %0d，时钟沿在 %0t", speed, $time), UVM_LOW)
    endtask
endclass

class config_test extends uvm_test;
    `uvm_component_utils(config_test)
    worker w1, w2;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        uvm_config_db #(int)::set(this, "w1", "speed", 4);       // 只给 w1
        uvm_config_db #(int)::set(this, "w9", "speed", 9);       // 没有叫 w9 的：谁也收不到，也没有提醒
        w1 = worker::type_id::create("w1", this);
        w2 = worker::type_id::create("w2", this);
    endfunction

    virtual task run_phase(uvm_phase phase);
        phase.raise_objection(this);
        #20;
        if (w1.speed != 4 || w2.speed != 1) `uvm_error("STEP", "配置没有送到")
        phase.drop_objection(this);
    endtask
endclass
