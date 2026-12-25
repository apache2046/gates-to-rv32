// 第一步：最小的 UVM 测试。
//   make step-hello               正常
//   make step-hello PLUS=+oops    忘了“举手”：仿真在 0 时刻就结束了，后面的事一件没做
class hello_test extends uvm_test;
    `uvm_component_utils(hello_test)             // 登记：以后可以按名字把它造出来

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual task run_phase(uvm_phase phase);
        if ($test$plusargs("oops") == 0)
            phase.raise_objection(this);         // 举手：我还没做完，先别结束
        #100;
        `uvm_info("HELLO", "100 ns 的工作做完了", UVM_LOW)
        phase.drop_objection(this);              // 放手：我这里可以结束了
    endtask
endclass
