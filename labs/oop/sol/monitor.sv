// 练习 monitor 的参考答案
package monitor_pkg;
    class record;
        bit [7:0] data;
        int       waited;
    endclass

    class hs_monitor;
        virtual hs_if     vif;
        mailbox #(record) box;
        int               violations = 0;

        function new(virtual hs_if vif, mailbox #(record) box);
            this.vif = vif;
            this.box = box;
        endfunction

        task run();
            record    r;
            int       waited = 0;                // 摆着的字节等了几个周期；大于 0：上个周期没被收下
            bit [7:0] held;
            forever begin
                @(vif.mon);
                if (vif.mon.rst) begin
                    waited = 0;
                    continue;
                end
                if (waited > 0 && (!vif.mon.valid || vif.mon.data != held)) begin
                    violations++;
                    if (!vif.mon.valid) waited = 0;
                end
                if (vif.mon.valid && vif.mon.ready) begin
                    r        = new;
                    r.data   = vif.mon.data;
                    r.waited = waited;
                    box.put(r);
                    waited = 0;
                end else if (vif.mon.valid) begin
                    waited++;
                    held = vif.mon.data;
                end
            end
        endtask
    endclass
endpackage
