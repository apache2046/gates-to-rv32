// 练习 monitor：补全 run()。它盯着一条 valid / ready 通道，做三件事：
//   1. 每成功传送一个字节，放一条记录进 box：data 是这个字节，waited 是它等了几个周期
//      （valid 为 1 而 ready 为 0 的周期数；一亮出来就被收下是 0）
//   2. 数违规：上个周期 valid 为 1 但没有被收下，这个周期 valid 却放下了，或者 data 变了，violations 加 1
//   3. rst 为 1 的时候什么都不算
// 采样一律用 vif.mon 里的信号，不要直接读 vif.valid。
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
            forever begin
                @(vif.mon);
                // 在这里写
            end
        endtask
    endclass
endpackage
