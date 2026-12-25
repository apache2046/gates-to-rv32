// 第六步：analysis port。一个组件广播，谁订阅谁收到；广播的一方不知道有几个听众。
class radio extends uvm_component;
    `uvm_component_utils(radio)
    uvm_analysis_port #(int) ap;

    function new(string name, uvm_component parent);
        super.new(name, parent);
        ap = new("ap", this);
    endfunction

    virtual task run_phase(uvm_phase phase);
        phase.raise_objection(this);
        for (int i = 1; i <= 3; i++) begin
            #10 $display("  %3t  广播 %0d", $time, i);
            ap.write(i);                         // 依次调用每个听众的 write()，不花仿真时间
        end
        phase.drop_objection(this);
    endtask
endclass

class adder extends uvm_subscriber #(int);       // 听众甲：求和
    `uvm_component_utils(adder)
    int sum = 0;
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual function void write(int t);
        sum += t;
        $display("       甲收到 %0d，累计 %0d", t, sum);
    endfunction
endclass

class counter extends uvm_subscriber #(int);     // 听众乙：数个数
    `uvm_component_utils(counter)
    int n = 0;
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction
    virtual function void write(int t);
        n++;
        $display("       乙收到第 %0d 个", n);
    endfunction
endclass

class tlm_test extends uvm_test;
    `uvm_component_utils(tlm_test)
    radio   r;
    adder   a;
    counter c;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        r = radio::type_id::create("r", this);
        a = adder::type_id::create("a", this);
        c = counter::type_id::create("c", this);
    endfunction

    virtual function void connect_phase(uvm_phase phase);
        r.ap.connect(a.analysis_export);
        r.ap.connect(c.analysis_export);         // 再来几个听众都行，radio 不用改
    endfunction

    virtual function void check_phase(uvm_phase phase);
        if (a.sum != 6 || c.n != 3) `uvm_error("STEP", "有听众漏听了")
    endfunction
endclass
