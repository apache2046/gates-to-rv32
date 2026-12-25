// env：把上面几件东西造出来，用 mailbox 接好，一起启动。
class env;
    virtual fifo_if      vif;
    int                  n;
    mailbox #(txn)       in_todo, out_todo;
    mailbox #(bit [7:0]) wrote, read;
    generator            gen_in, gen_out;
    in_driver            drv_in;
    out_driver           drv_out;
    monitor              mon;
    scoreboard           sb;
    coverage             cov;

    function new(virtual fifo_if vif, int n);
        this.vif = vif;
        this.n   = n;
        in_todo  = new(4);                       // 最多存 4 笔：generator 不会一口气跑到头
        out_todo = new(4);
        wrote    = new;
        read     = new;
        gen_in   = new(in_todo, n);
        gen_out  = new(out_todo, n);
        drv_in   = new(vif, in_todo);
        drv_out  = new(vif, out_todo);
        cov      = new;
        mon      = new(vif, wrote, read, cov);
        sb       = new(wrote, read);
    endfunction

    task reset();
        vif.drv.rst       <= 1'b1;
        vif.drv.in_valid  <= 1'b0;
        vif.drv.in_data   <= 8'h00;
        vif.drv.out_ready <= 1'b0;
        repeat (3) @(vif.drv);
        vif.drv.rst <= 1'b0;
        @(vif.drv);
    endtask

    task run();
        reset();
        fork
            drv_in.run();
            drv_out.run();
            mon.run();
            sb.run();
            gen_in.run();
            gen_out.run();
        join_none
        fork
            wait (sb.matched >= n || sb.errors > 0);                 // 全部对上，或者已经出错
            begin
                repeat (60 * n + 1000) @(vif.drv);                   // 保险：不会无限等下去
                sb.fail($sformatf("等了太久，只对上 %0d 笔", sb.matched));
            end
        join_any
        disable fork;
    endtask

    function void report(string name);
        $display("%s：对上 %0d 笔，错 %0d 处，功能覆盖 %0.1f%%", name, sb.matched, sb.errors, cov.pct());
    endfunction
endclass
