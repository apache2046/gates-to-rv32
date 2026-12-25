// agent：和一个接口打交道需要的全套东西：两个 driver、两个 sequencer、一个 monitor。

typedef struct packed {                          // monitor 每个周期看到的东西
    bit       in_valid, in_ready;
    bit [7:0] in_data;
    bit       out_valid, out_ready;
    bit [7:0] out_data;
} beat_t;

class in_driver extends uvm_driver #(fifo_item);
    `uvm_component_utils(in_driver)
    virtual fifo_if vif;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        if (!uvm_config_db #(virtual fifo_if)::get(this, "", "vif", vif)) `uvm_fatal("CFG", "没有拿到 vif")
    endfunction

    virtual task reset_phase(uvm_phase phase);   // 复位阶段没结束，谁也不会进入 main 阶段
        phase.raise_objection(this);
        vif.drv.rst       <= 1'b1;
        vif.drv.in_valid  <= 1'b0;
        vif.drv.in_data   <= 8'h00;
        repeat (3) @(vif.drv);
        vif.drv.rst <= 1'b0;
        @(vif.drv);
        phase.drop_objection(this);
    endtask

    virtual task main_phase(uvm_phase phase);
        forever begin
            seq_item_port.get_next_item(req);
            repeat (int'(req.gap)) @(vif.drv);
            vif.drv.in_valid <= 1'b1;
            vif.drv.in_data  <= req.data;
            do @(vif.drv); while (!vif.drv.in_ready);
            vif.drv.in_valid <= 1'b0;
            seq_item_port.item_done();
        end
    endtask
endclass

class out_driver extends uvm_driver #(fifo_item);
    `uvm_component_utils(out_driver)
    virtual fifo_if vif;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        if (!uvm_config_db #(virtual fifo_if)::get(this, "", "vif", vif)) `uvm_fatal("CFG", "没有拿到 vif")
    endfunction

    virtual task reset_phase(uvm_phase phase);
        vif.drv.out_ready <= 1'b0;
    endtask

    virtual task main_phase(uvm_phase phase);
        forever begin
            seq_item_port.get_next_item(req);
            repeat (int'(req.gap)) @(vif.drv);
            vif.drv.out_ready <= 1'b1;
            do @(vif.drv); while (!vif.drv.out_valid);
            vif.drv.out_ready <= 1'b0;
            seq_item_port.item_done();
        end
    endtask
endclass

class fifo_monitor extends uvm_monitor;
    `uvm_component_utils(fifo_monitor)
    virtual fifo_if              vif;
    uvm_analysis_port #(beat_t)  ap;             // 广播出去：谁要听，自己来接

    function new(string name, uvm_component parent);
        super.new(name, parent);
        ap = new("ap", this);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        if (!uvm_config_db #(virtual fifo_if)::get(this, "", "vif", vif)) `uvm_fatal("CFG", "没有拿到 vif")
    endfunction

    virtual task run_phase(uvm_phase phase);
        beat_t b;
        forever begin
            @(vif.mon);
            if (!vif.mon.rst) begin
                b = '{in_valid: vif.mon.in_valid, in_ready: vif.mon.in_ready, in_data: vif.mon.in_data,
                      out_valid: vif.mon.out_valid, out_ready: vif.mon.out_ready, out_data: vif.mon.out_data};
                ap.write(b);
            end
        end
    endtask
endclass

class fifo_agent extends uvm_agent;
    `uvm_component_utils(fifo_agent)
    uvm_sequencer #(fifo_item) in_sqr, out_sqr;
    in_driver                  in_drv;
    out_driver                 out_drv;
    fifo_monitor               mon;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        mon = fifo_monitor::type_id::create("mon", this);
        if (get_is_active() == UVM_ACTIVE) begin                 // 被动模式：只听不说，装进更大的系统时用
            in_sqr  = uvm_sequencer #(fifo_item)::type_id::create("in_sqr", this);
            out_sqr = uvm_sequencer #(fifo_item)::type_id::create("out_sqr", this);
            in_drv  = in_driver::type_id::create("in_drv", this);
            out_drv = out_driver::type_id::create("out_drv", this);
        end
    endfunction

    virtual function void connect_phase(uvm_phase phase);
        if (get_is_active() == UVM_ACTIVE) begin
            in_drv.seq_item_port.connect(in_sqr.seq_item_export);
            out_drv.seq_item_port.connect(out_sqr.seq_item_export);
        end
    endfunction
endclass
