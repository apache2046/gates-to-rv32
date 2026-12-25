// monitor：把信号翻译回“写入了一个”“读出了一个”。它不知道 driver 想做什么，只相信自己看到的。
class monitor;
    virtual fifo_if      vif;
    mailbox #(bit [7:0]) wrote, read;
    coverage             cov;

    function new(virtual fifo_if vif, mailbox #(bit [7:0]) wrote, read, coverage cov);
        this.vif   = vif;
        this.wrote = wrote;
        this.read  = read;
        this.cov   = cov;
    endfunction

    task run();
        forever begin
            @(vif.mon);
            if (!vif.mon.rst) begin
                if (vif.mon.in_valid && vif.mon.in_ready)   wrote.put(vif.mon.in_data);
                if (vif.mon.out_valid && vif.mon.out_ready) read.put(vif.mon.out_data);
                cov.sample(vif.mon.in_valid, vif.mon.in_ready, vif.mon.in_data,
                           vif.mon.out_valid, vif.mon.out_ready);
            end
        end
    endtask
endclass
