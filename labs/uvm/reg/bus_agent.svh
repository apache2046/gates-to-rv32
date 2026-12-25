// 总线这一侧：一次读或写是一笔 transaction。

class bus_item extends uvm_sequence_item;
    `uvm_object_utils(bus_item)
    rand bit        write;
    rand bit [4:0]  addr;
    rand bit [31:0] data;                        // 写：要写的数；读：做完以后是读回来的数
    int             gap = 0;                     // 发出之前先空几个周期
    longint         cycle;                       // monitor 填：第几个时钟沿上被接受
    bit             irq;                         // monitor 填：被接受的那个周期，中断线是几

    function new(string name = "bus_item");
        super.new(name);
    endfunction

    virtual function string convert2string();
        return $sformatf("%s %h：%h", write ? "写" : "读", addr, data);
    endfunction
endclass

class bus_driver extends uvm_driver #(bus_item);
    `uvm_component_utils(bus_driver)
    virtual tmr_if vif;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        if (!uvm_config_db #(virtual tmr_if)::get(this, "", "vif", vif)) `uvm_fatal("CFG", "没有拿到 vif")
    endfunction

    virtual task reset_phase(uvm_phase phase);
        phase.raise_objection(this);
        vif.drv.rst       <= 1'b1;
        vif.drv.req_valid <= 1'b0;
        repeat (3) @(vif.drv);
        vif.drv.rst <= 1'b0;
        @(vif.drv);
        phase.drop_objection(this);
    endtask

    virtual task main_phase(uvm_phase phase);
        forever begin
            seq_item_port.get_next_item(req);
            repeat (req.gap) @(vif.drv);
            vif.drv.req_valid <= 1'b1;
            vif.drv.req_write <= req.write;
            vif.drv.req_addr  <= req.addr;
            vif.drv.req_wdata <= req.data;
            do @(vif.drv); while (!vif.drv.req_ready);
            vif.drv.req_valid <= 1'b0;
            do @(vif.drv); while (!vif.drv.rsp_valid);
            if (!req.write) req.data = vif.drv.rsp_rdata;        // 读回来的数放进同一个对象，sequence 就看得到
            seq_item_port.item_done();
        end
    endtask
endclass

class bus_monitor extends uvm_monitor;
    `uvm_component_utils(bus_monitor)
    virtual tmr_if                vif;
    uvm_analysis_port #(bus_item) ap;

    function new(string name, uvm_component parent);
        super.new(name, parent);
        ap = new("ap", this);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        if (!uvm_config_db #(virtual tmr_if)::get(this, "", "vif", vif)) `uvm_fatal("CFG", "没有拿到 vif")
    endfunction

    virtual task run_phase(uvm_phase phase);
        bus_item t;
        longint  cycle = 0;
        forever begin
            @(vif.mon);
            cycle++;
            if (vif.mon.rsp_valid && t != null) begin            // 应答到了，这一笔才算完整
                if (!t.write) t.data = vif.mon.rsp_rdata;
                ap.write(t);
                t = null;
            end
            if (!vif.mon.rst && vif.mon.req_valid && vif.mon.req_ready) begin
                t       = bus_item::type_id::create("t");
                t.write = vif.mon.req_write;
                t.addr  = vif.mon.req_addr;
                t.data  = vif.mon.req_wdata;
                t.cycle = cycle;
                t.irq   = vif.mon.irq;
            end
        end
    endtask
endclass

class bus_agent extends uvm_agent;
    `uvm_component_utils(bus_agent)
    uvm_sequencer #(bus_item) sqr;
    bus_driver                drv;
    bus_monitor               mon;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        mon = bus_monitor::type_id::create("mon", this);
        if (get_is_active() == UVM_ACTIVE) begin
            sqr = uvm_sequencer #(bus_item)::type_id::create("sqr", this);
            drv = bus_driver::type_id::create("drv", this);
        end
    endfunction

    virtual function void connect_phase(uvm_phase phase);
        if (get_is_active() == UVM_ACTIVE) drv.seq_item_port.connect(sqr.seq_item_export);
    endfunction
endclass
