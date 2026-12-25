// 练习 factory 的参考答案

class zero_item extends fifo_item;
    `uvm_object_utils(zero_item)
    function new(string name = "zero_item");
        super.new(name);
    endfunction
    virtual function void shape();
        if (dice[7]) data = 8'h00;               // dice 的最低几位已经用来定间隔，最高位还闲着
    endfunction
endclass

class zero_test extends base_test;
    `uvm_component_utils(zero_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual function void build_phase(uvm_phase phase);
        super.build_phase(phase);
        fifo_item::type_id::set_type_override(zero_item::get_type());
    endfunction
endclass
