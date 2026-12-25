// 第四步：factory。造东西的代码不改一个字，造出来的东西却换了。
class snack extends uvm_object;
    `uvm_object_utils(snack)
    function new(string name = "snack");
        super.new(name);
    endfunction
    virtual function string taste();
        return "原味";
    endfunction
endclass

class spicy_snack extends snack;
    `uvm_object_utils(spicy_snack)
    function new(string name = "spicy_snack");
        super.new(name);
    endfunction
    virtual function string taste();
        return "辣味";
    endfunction
endclass

class shop extends uvm_component;
    `uvm_component_utils(shop)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    function string sell();
        snack a = snack::type_id::create("a", this);     // 向 factory 要：它说了算
        snack b = new("b");                              // 自己造：谁也换不掉
        return {"create 得到", a.taste(), "，new 得到", b.taste()};
    endfunction
endclass

class factory_test extends uvm_test;
    `uvm_component_utils(factory_test)
    shop east, west;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        east = shop::type_id::create("east", this);
        west = shop::type_id::create("west", this);
    endfunction

    virtual task run_phase(uvm_phase phase);
        $display("  没有替换：          东店 %s", east.sell());
        set_inst_override_by_type("west.*", snack::get_type(), spicy_snack::get_type());
        $display("  只替换西店：        东店 %s", east.sell());
        $display("                      西店 %s", west.sell());
        snack::type_id::set_type_override(spicy_snack::get_type());
        $display("  全部替换：          东店 %s", east.sell());
        if (east.sell() != "create 得到辣味，new 得到原味") `uvm_error("STEP", "替换没有起作用")
    endtask
endclass
