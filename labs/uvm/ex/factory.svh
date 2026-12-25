// 练习 factory：不改 tb/ 下的任何文件，让 100 笔之内就抓得住错误 E（写 0 的时候省掉了写操作）。
// 错误 E 只有在“一个位置原来不是 0，现在要写 0”的时候才看得出来，而均匀随机的数据里 0 只占 1/256。
//   1. 写好 zero_item：大约一半的数据是 8'h00，其余照旧
//   2. 在 zero_test 里告诉 factory：凡是要 fifo_item 的地方，都给 zero_item

class zero_item extends fifo_item;
    `uvm_object_utils(zero_item)
    function new(string name = "zero_item");
        super.new(name);
    endfunction
    // 在这里改写 shape()
endclass

class zero_test extends base_test;
    `uvm_component_utils(zero_test)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual function void build_phase(uvm_phase phase);
        super.build_phase(phase);
        // 在这里登记替换
    endfunction
endclass
