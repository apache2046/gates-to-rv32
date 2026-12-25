// 练习 regs 的参考答案

class pwm_ctrl_reg extends tmr_reg;
    `uvm_object_utils(pwm_ctrl_reg)
    uvm_reg_field en, inv;
    function new(string name = "pwm_ctrl_reg");
        super.new(name);
    endfunction
    virtual function void build();
        en  = field("en",  1, 0, "RW", 0);
        inv = field("inv", 1, 1, "RW", 0);
    endfunction
endclass

class pwm_period_reg extends tmr_reg;
    `uvm_object_utils(pwm_period_reg)
    uvm_reg_field value;
    function new(string name = "pwm_period_reg");
        super.new(name);
    endfunction
    virtual function void build();
        value = field("value", 8, 0, "RW", 'hFF);
    endfunction
endclass

class pwm_duty_reg extends tmr_reg;
    `uvm_object_utils(pwm_duty_reg)
    uvm_reg_field value;
    function new(string name = "pwm_duty_reg");
        super.new(name);
    endfunction
    virtual function void build();
        value = field("value", 8, 0, "RW", 'h80);
    endfunction
endclass

class pwm_flags_reg extends tmr_reg;
    `uvm_object_utils(pwm_flags_reg)
    uvm_reg_field wrap;
    function new(string name = "pwm_flags_reg");
        super.new(name);
    endfunction
    virtual function void build();
        wrap = field("wrap", 1, 0, "W1C", 0, 1);                 // 硬件会置 1
    endfunction
endclass

class pwm_id_reg extends tmr_reg;
    `uvm_object_utils(pwm_id_reg)
    uvm_reg_field value;
    function new(string name = "pwm_id_reg");
        super.new(name);
    endfunction
    virtual function void build();
        value = field("value", 32, 0, "RO", 'h5057_4D01);
    endfunction
endclass

class pwm_regs extends uvm_reg_block;
    `uvm_object_utils(pwm_regs)
    pwm_ctrl_reg   ctrl;
    pwm_period_reg period;
    pwm_duty_reg   duty;
    pwm_flags_reg  flags;
    pwm_id_reg     id;

    function new(string name = "pwm_regs");
        super.new(name, UVM_NO_COVERAGE);
    endfunction

    virtual function void build();
        ctrl   = pwm_ctrl_reg::type_id::create("ctrl");
        period = pwm_period_reg::type_id::create("period");
        duty   = pwm_duty_reg::type_id::create("duty");
        flags  = pwm_flags_reg::type_id::create("flags");
        id     = pwm_id_reg::type_id::create("id");
        ctrl.configure(this);    ctrl.build();
        period.configure(this);  period.build();
        duty.configure(this);    duty.build();
        flags.configure(this);   flags.build();
        id.configure(this);      id.build();
        default_map = create_map("bus", 0, 4, UVM_LITTLE_ENDIAN);
        default_map.add_reg(ctrl,   'h00);
        default_map.add_reg(period, 'h04);
        default_map.add_reg(duty,   'h08);
        default_map.add_reg(flags,  'h0C);
        default_map.add_reg(id,     'h10);
        lock_model();
    endfunction
endclass
