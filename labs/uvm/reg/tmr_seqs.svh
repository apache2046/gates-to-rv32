// 三段针对性的 sequence。前两段用寄存器模型，说“读哪个寄存器”，不说地址；第三段要精确到周期，直接发 transaction。

class reg_seq extends uvm_sequence;              // 共同的部分：拿着寄存器模型，读写时顺便检查状态
    tmr_regs     regs;
    uvm_status_e st;

    function new(string name = "reg_seq");
        super.new(name);
    endfunction

    task wr(uvm_reg r, uvm_reg_data_t v);
        r.write(st, v, .parent(this));
    endtask

    task rd(uvm_reg r, output uvm_reg_data_t v);
        r.read(st, v, .parent(this));
    endtask

    task expect_read(uvm_reg r, uvm_reg_data_t want, string what);
        uvm_reg_data_t v;
        rd(r, v);
        if (v != want) `uvm_error("SEQ", $sformatf("%s：%s 读出 %0h，应为 %0h", what, r.get_name(), v, want))
    endtask
endclass

// 写任何一个寄存器，都不应该动到别的寄存器
class isolate_seq extends reg_seq;
    `uvm_object_utils(isolate_seq)
    function new(string name = "isolate_seq");
        super.new(name);
    endfunction

    virtual task body();
        uvm_reg all [$];
        regs.get_registers(all);
        foreach (all[i]) begin
            if (all[i].get_name() == "ctrl") continue;           // 写 CTRL 会启动计数，别的寄存器理应跟着变
            wr(all[i], 'hFFFF_FFFF);
            foreach (all[k]) all[k].mirror(st, UVM_CHECK, .parent(this));        // 读出来，和镜像值比
        end
    endtask
endclass

// 走一遍软件会做的事：装数、启动、等完成、清标志
class event_seq extends reg_seq;
    `uvm_object_utils(event_seq)
    function new(string name = "event_seq");
        super.new(name);
    endfunction

    virtual task body();
        uvm_reg_data_t v;
        int            polls = 0;
        wr(regs.load, 20);
        wr(regs.ctrl, 'b101);                    // 只走一次，数完要中断
        do begin
            rd(regs.status, v);
            polls++;
        end while (v == 0 && polls < 50);
        if (v == 0) `uvm_error("SEQ", "等了 50 次，DONE 还没有来")
        expect_read(regs.ctrl, 'b100, "数完以后 EN 应当自己回到 0");
        wr(regs.status, 0);
        expect_read(regs.status, 1, "写 0 不应当清掉 DONE");
        wr(regs.status, 1);
        expect_read(regs.status, 0, "写 1 应当清掉 DONE");
    endtask
endclass

// 清标志的时刻，从“远早于数完”一个周期一个周期地挪到“晚于数完”，中间必有一次正好撞上
class race_seq extends uvm_sequence #(bus_item);
    `uvm_object_utils(race_seq)
    int len = 6;                                 // LOAD 的值

    function new(string name = "race_seq");
        super.new(name);
    endfunction

    task send(bit write, bit [4:0] addr, bit [31:0] data, int gap);
        req = bus_item::type_id::create("req");
        start_item(req);
        req.write = write;
        req.addr  = addr;
        req.data  = data;
        req.gap   = gap;
        finish_item(req);
    endtask

    virtual task body();
        send(1, 5'h04, len, 0);
        for (int g = 0; g <= len + 3; g++) begin
            send(1, 5'h0C, 1, 0);                // 先清干净
            send(1, 5'h00, 1, 0);                // 启动
            send(1, 5'h0C, 1, g);                // 空 g 个周期再清一次
            send(0, 5'h0C, 0, len + 4);          // 等它肯定数完，看 DONE 还在不在：由参考模型判断对错
        end
    endtask
endclass

// 随机读写：地址、数据、间隔都随机，LOAD 挑小的数，好让“数到头”经常发生
class random_seq extends uvm_sequence #(bus_item);
    `uvm_object_utils(random_seq)
    int n = 1000;

    function new(string name = "random_seq");
        super.new(name);
    endfunction

    virtual task body();
        repeat (n) begin
            req = bus_item::type_id::create("req");
            start_item(req);
            void'(req.randomize());
            req.addr[4:2] = 3'($urandom_range(5));               // 五个寄存器，外加一个没有定义的地址
            if (req.addr[4:2] == 3'd1) req.data[15:4] = '0;      // LOAD ≤ 15
            req.gap = ($urandom_range(3) == 0) ? $urandom_range(12) : 0;
            finish_item(req);
        end
    endtask
endclass
