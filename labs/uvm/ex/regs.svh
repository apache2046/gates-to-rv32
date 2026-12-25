// 练习 regs：照着 pwm.sv 开头的那张表，写出脉宽调制器的寄存器模型。
// 可以参考 reg/tmr_regs.svh 的写法；tmr_reg 这个基类（里面有 field 函数）可以直接继承。
// 要求：
//   五个寄存器的 handle 依次叫 ctrl、period、duty、flags、id；字段的名字用表里的（小写：en、inv、value、wrap）
//   地址、字段的位置和宽度、访问方式、复位值都和表一致
//   硬件自己会改动的字段要标成 volatile，否则内置的检查会误报

class pwm_ctrl_reg extends tmr_reg;              // 这一个已经写好，其余四个照着来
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

class pwm_regs extends uvm_reg_block;
    `uvm_object_utils(pwm_regs)
    pwm_ctrl_reg ctrl;

    function new(string name = "pwm_regs");
        super.new(name, UVM_NO_COVERAGE);
    endfunction

    virtual function void build();
        ctrl = pwm_ctrl_reg::type_id::create("ctrl");  ctrl.configure(this);  ctrl.build();
        default_map = create_map("bus", 0, 4, UVM_LITTLE_ENDIAN);
        default_map.add_reg(ctrl, 'h00);
        lock_model();
    endfunction
endclass
