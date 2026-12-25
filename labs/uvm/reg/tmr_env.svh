class tmr_env extends uvm_env;
    `uvm_component_utils(tmr_env)
    bus_agent                      agt;
    tmr_scoreboard                 sb;
    tmr_regs                       regs;
    tmr_adapter                    adp;
    uvm_reg_predictor #(bus_item)  pred;         // 听着 monitor，把寄存器模型里的镜像值更新成最新

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        agt  = bus_agent::type_id::create("agt", this);
        sb   = tmr_scoreboard::type_id::create("sb", this);
        pred = uvm_reg_predictor #(bus_item)::type_id::create("pred", this);
        adp  = tmr_adapter::type_id::create("adp");
        regs = tmr_regs::type_id::create("regs");
        regs.build();
        regs.reset();                            // 镜像值取复位值。忘了这一句，镜像全是 0，正确的电路也会被误报
    endfunction

    virtual function void connect_phase(uvm_phase phase);
        regs.default_map.set_sequencer(agt.sqr, adp);            // 读写寄存器 → 经过 adp → 在这个 sequencer 上发出去
        regs.default_map.set_auto_predict(0);
        pred.map     = regs.default_map;
        pred.adapter = adp;
        agt.mon.ap.connect(pred.bus_in);
        if ($test$plusargs("nosb") == 0) agt.mon.ap.connect(sb.analysis_export);   // +nosb：不要参考模型，看看少了它会漏掉什么
    endfunction
endclass
