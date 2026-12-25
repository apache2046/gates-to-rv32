// 两个 driver：一个往里送，一个往外取。它们把 transaction 翻译成一个周期一个周期的信号。
class in_driver;
    virtual fifo_if vif;
    mailbox #(txn)  todo;

    function new(virtual fifo_if vif, mailbox #(txn) todo);
        this.vif  = vif;
        this.todo = todo;
    endfunction

    task run();
        txn t;
        forever begin
            todo.get(t);
            repeat (int'(t.gap)) @(vif.drv);
            vif.drv.in_valid <= 1'b1;
            vif.drv.in_data  <= t.data;
            do @(vif.drv); while (!vif.drv.in_ready);        // 等到对方收下
            vif.drv.in_valid <= 1'b0;
        end
    endtask
endclass

class out_driver;
    virtual fifo_if vif;
    mailbox #(txn)  todo;

    function new(virtual fifo_if vif, mailbox #(txn) todo);
        this.vif  = vif;
        this.todo = todo;
    endfunction

    task run();
        txn t;
        forever begin
            todo.get(t);
            repeat (int'(t.gap)) @(vif.drv);
            vif.drv.out_ready <= 1'b1;
            do @(vif.drv); while (!vif.drv.out_valid);       // 等到真的取走一个
            vif.drv.out_ready <= 1'b0;
        end
    endtask
endclass
