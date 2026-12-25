// 第七步：sequence、sequencer、driver 三方怎样握手。只打印时间，不接电路。
class job extends uvm_sequence_item;
    `uvm_object_utils(job)
    int id;
    int len;                                     // 干多久
    function new(string name = "job");
        super.new(name);
    endfunction
endclass

class job_seq extends uvm_sequence #(job);       // 决定“送什么”
    `uvm_object_utils(job_seq)
    function new(string name = "job_seq");
        super.new(name);
    endfunction

    virtual task body();
        for (int i = 1; i <= 2; i++) begin
            req = job::type_id::create("req");
            $display("  %3t  sequence  第 %0d 件：排队", $time, i);
            start_item(req);                     // 等到 driver 来要
            req.id  = i;                         // 到这时才定内容：越晚决定，越能照顾当时的情形
            req.len = 10 * i;
            $display("  %3t  sequence  第 %0d 件：轮到了，填好内容", $time, i);
            finish_item(req);                    // 等到 driver 说做完
            $display("  %3t  sequence  第 %0d 件：确认做完", $time, i);
        end
    endtask
endclass

class job_driver extends uvm_driver #(job);      // 决定“怎么送”
    `uvm_component_utils(job_driver)
    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual task run_phase(uvm_phase phase);
        #5;                                      // 先忙别的
        forever begin
            seq_item_port.get_next_item(req);    // 要一件；没有就等
            $display("  %3t            driver  开始做第 %0d 件", $time, req.id);
            #(req.len);
            $display("  %3t            driver  做完第 %0d 件", $time, req.id);
            seq_item_port.item_done();           // 告诉对方做完了
        end
    endtask
endclass

class seq_test extends uvm_test;
    `uvm_component_utils(seq_test)
    uvm_sequencer #(job) sqr;                    // 牵线的一方：排队、仲裁，自己不看内容
    job_driver           drv;

    function new(string name, uvm_component parent);
        super.new(name, parent);
    endfunction

    virtual function void build_phase(uvm_phase phase);
        sqr = uvm_sequencer #(job)::type_id::create("sqr", this);
        drv = job_driver::type_id::create("drv", this);
    endfunction

    virtual function void connect_phase(uvm_phase phase);
        drv.seq_item_port.connect(sqr.seq_item_export);
    endfunction

    virtual task run_phase(uvm_phase phase);
        job_seq s = job_seq::type_id::create("s");
        phase.raise_objection(this);
        s.start(sqr);                            // 在这个 sequencer 上跑这段 sequence，跑完才返回
        $display("  %3t  test      sequence 跑完了", $time);
        phase.drop_objection(this);
    endtask
endclass
