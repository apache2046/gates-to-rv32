// 寄存器模型：把规格书里“地址、字段、读写规则、复位值”那张表，写成程序能用的对象。

class tmr_reg extends uvm_reg;                   // 五个寄存器共同的部分：加一个字段只要一行
    function new(string name = "tmr_reg");
        super.new(name, 32, UVM_NO_COVERAGE);
    endfunction

    // vol = 1：硬件自己会改动它。内置的检查不会拿这种字段和镜像值比较
    function uvm_reg_field field(string name, int size, int lsb, string access, uvm_reg_data_t reset, bit vol = 0);
        field = uvm_reg_field::type_id::create(name);
        field.configure(this, size, lsb, access, vol, reset, 1, 1, 0);
    endfunction
endclass

class ctrl_reg extends tmr_reg;
    `uvm_object_utils(ctrl_reg)
    uvm_reg_field en, loop, ie;
    function new(string name = "ctrl_reg");
        super.new(name);
    endfunction
    virtual function void build();
        en   = field("en",   1, 0, "RW", 0, 1);  // 数完以后硬件会自己清掉
        loop = field("loop", 1, 1, "RW", 0);
        ie   = field("ie",   1, 2, "RW", 0);
    endfunction
endclass

class load_reg extends tmr_reg;
    `uvm_object_utils(load_reg)
    uvm_reg_field value;
    function new(string name = "load_reg");
        super.new(name);
    endfunction
    virtual function void build();
        value = field("value", 16, 0, "RW", 'h00FF);
    endfunction
endclass

class count_reg extends tmr_reg;
    `uvm_object_utils(count_reg)
    uvm_reg_field value;
    function new(string name = "count_reg");
        super.new(name);
    endfunction
    virtual function void build();
        value = field("value", 16, 0, "RO", 0, 1);
    endfunction
endclass

class status_reg extends tmr_reg;
    `uvm_object_utils(status_reg)
    uvm_reg_field done;
    function new(string name = "status_reg");
        super.new(name);
    endfunction
    virtual function void build();
        done = field("done", 1, 0, "W1C", 0, 1); // W1C：写 1 清零，写 0 不动
    endfunction
endclass

class id_reg extends tmr_reg;
    `uvm_object_utils(id_reg)
    uvm_reg_field value;
    function new(string name = "id_reg");
        super.new(name);
    endfunction
    virtual function void build();
        value = field("value", 32, 0, "RO", 'h544D_5201);
    endfunction
endclass

class tmr_regs extends uvm_reg_block;            // 五个寄存器，加上一张地址表
    `uvm_object_utils(tmr_regs)
    ctrl_reg   ctrl;
    load_reg   load;
    count_reg  count;
    status_reg status;
    id_reg     id;

    function new(string name = "tmr_regs");
        super.new(name, UVM_NO_COVERAGE);
    endfunction

    virtual function void build();
        ctrl   = ctrl_reg::type_id::create("ctrl");      ctrl.configure(this);    ctrl.build();
        load   = load_reg::type_id::create("load");      load.configure(this);    load.build();
        count  = count_reg::type_id::create("count");    count.configure(this);   count.build();
        status = status_reg::type_id::create("status");  status.configure(this);  status.build();
        id     = id_reg::type_id::create("id");          id.configure(this);      id.build();
        default_map = create_map("bus", 0, 4, UVM_LITTLE_ENDIAN);
        default_map.add_reg(ctrl,   'h00);
        default_map.add_reg(load,   'h04);
        default_map.add_reg(count,  'h08);
        default_map.add_reg(status, 'h0C);
        default_map.add_reg(id,     'h10);
        lock_model();
    endfunction
endclass

// 转接头：“读写某个寄存器”和“总线上的一笔 transaction”互相翻译
class tmr_adapter extends uvm_reg_adapter;
    `uvm_object_utils(tmr_adapter)

    function new(string name = "tmr_adapter");
        super.new(name);
        supports_byte_enable = 0;
        provides_responses   = 0;                // 读回来的数就在原来的 item 里，driver 不另发应答
    endfunction

    virtual function uvm_sequence_item reg2bus(const ref uvm_reg_bus_op rw);
        bus_item t = bus_item::type_id::create("t");
        t.write = (rw.kind == UVM_WRITE);
        t.addr  = rw.addr[4:0];
        t.data  = rw.data[31:0];
        return t;
    endfunction

    virtual function void bus2reg(uvm_sequence_item bus_item, ref uvm_reg_bus_op rw);
        tmr_uvm_pkg::bus_item t;
        if ($cast(t, bus_item) == 0) `uvm_fatal("ADP", "这不是总线上的 transaction")
        rw.kind   = t.write ? UVM_WRITE : UVM_READ;
        rw.addr   = uvm_reg_addr_t'(t.addr);
        rw.data   = uvm_reg_data_t'(t.data);
        rw.status = UVM_IS_OK;
    endfunction
endclass
