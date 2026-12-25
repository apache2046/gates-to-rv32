// 第二步：报告。每条消息有轻重（INFO、WARNING、ERROR、FATAL），INFO 还有详细程度。
//   make step-report                               默认只看得到 UVM_MEDIUM 及更重要的
//   make step-report PLUS=+UVM_VERBOSITY=UVM_HIGH  连细节一起看
//   make step-report PLUS=+bad                     记一条错误：测试照样跑完，但结论是 FAIL
class report_test extends uvm_test;
    `uvm_component_utils(report_test)

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual task run_phase(uvm_phase phase);
        phase.raise_objection(this);
        `uvm_info("STEP", "UVM_LOW：每次都想看到的", UVM_LOW)
        `uvm_info("STEP", "UVM_MEDIUM：平常看的", UVM_MEDIUM)
        `uvm_info("STEP", "UVM_HIGH：查问题时才看的", UVM_HIGH)
        if ($test$plusargs("bad") != 0) `uvm_error("STEP", "数据不对：读出 3，应为 4")
        #10;
        `uvm_info("STEP", "出过错也会走到这里", UVM_LOW)
        phase.drop_objection(this);
    endtask
endclass
