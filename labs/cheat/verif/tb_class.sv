// class 测试台的骨架，一个文件。DUT 是 valid / ready 接口的 fifo（hs_reg、skid 也能直接换上来）
`timescale 1ns/1ps
`ifndef DUT
`define DUT fifo
`endif

interface stream_if (input logic clk);                  // 信号收成一束，class 通过它碰到电路
    logic       rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;
    clocking drv @(posedge clk);                        // 沿之前采样，沿之后 1 ns 才改：没有竞争
        default input #1step output #1;
        output rst, in_valid, in_data, out_ready;
        input  in_ready;
    endclocking
    clocking mon @(posedge clk);                        // 只看不动
        default input #1step;
        input rst, in_valid, in_ready, in_data, out_valid, out_ready, out_data;
    endclocking
endinterface

package stream_pkg;
    class txn;                                          // 一笔 transaction：数据，和送它之前空几个周期
        rand bit [7:0] data;
        rand int       gap;
        constraint c_data { data dist {8'h00 := 1, 8'hff := 1, [8'h01:8'hfe] :/ 4}; }
        constraint c_gap  { gap  dist {0 := 6, [1:3] :/ 2, 20 := 1}; }
    endclass

    class driver;                                       // transaction → 信号
        virtual stream_if vif;
        mailbox #(txn)    todo;
        function new(virtual stream_if vif, mailbox #(txn) todo);
            this.vif  = vif;
            this.todo = todo;
        endfunction
        task run();
            txn t;
            forever begin
                todo.get(t);                            // 信箱空着就在这里等
                repeat (t.gap) @(vif.drv);
                vif.drv.in_valid <= 1'b1;
                vif.drv.in_data  <= t.data;
                do @(vif.drv); while (!vif.drv.in_ready);
                vif.drv.in_valid <= 1'b0;
            end
        endtask
    endclass

    class scoreboard;                                   // 信号 → 核对，顺便记覆盖率
        virtual stream_if vif;
        bit [7:0]         want [$];
        int               n_out = 0, errors = 0;
        int               level;
        bit               push, pop;
        covergroup cg;
            cp_level: coverpoint level { bins empty = {0}; bins some = {[1:15]}; bins full = {16}; }
            cp_move:  coverpoint {push, pop};           // 不写 bins：四个取值各一个仓
            both:     cross cp_level, cp_move {
                ignore_bins no_pop  = binsof(cp_level.empty) &&         // 空的时候不可能取走
                                      binsof(cp_move) intersect {2'b01, 2'b11};
                ignore_bins no_push = binsof(cp_level.full) &&          // 满的时候不可能收下
                                      binsof(cp_move) intersect {2'b10, 2'b11};
            }
        endgroup
        function new(virtual stream_if vif);
            this.vif = vif;
            cg = new;                                   // class 里的 covergroup 要在 new 里造出来
        endfunction
        task run();
            forever begin
                @(vif.mon);
                if (vif.mon.rst) continue;
                push  = vif.mon.in_valid && vif.mon.in_ready;
                pop   = vif.mon.out_valid && vif.mon.out_ready;
                level = want.size();
                cg.sample();
                if (pop) begin
                    n_out++;
                    if (want.size() == 0 || vif.mon.out_data !== want.pop_front()) errors++;
                end
                if (push) want.push_back(vif.mon.in_data);
            end
        endtask
    endclass
endpackage

module tb_class;
    import stream_pkg::*;
    localparam int N = 200;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    stream_if bus (.clk);
    `DUT dut (.clk, .rst(bus.rst),
              .in_valid(bus.in_valid), .in_ready(bus.in_ready), .in_data(bus.in_data),
              .out_valid(bus.out_valid), .out_ready(bus.out_ready), .out_data(bus.out_data));

    initial begin
        automatic mailbox #(txn) todo = new;
        automatic driver         drv  = new(bus, todo);
        automatic scoreboard     sb   = new(bus);
        automatic txn            t;
        bus.drv.rst      <= 1'b1;
        bus.drv.in_valid <= 1'b0;
        repeat (2) @(bus.drv);
        bus.drv.rst <= 1'b0;
        fork
            drv.run();
            sb.run();
            forever begin                               // 下游：时收时停
                bus.drv.out_ready <= $urandom_range(9) < 7;
                @(bus.drv);
            end
        join_none
        for (int i = 0; i < N; i++) begin
            t = new;                                    // 每一笔都要 new：放进信箱的是把手，不是内容
            if (t.randomize() == 0) $fatal(1, "约束互相矛盾");
            if (i >= N / 2 && i < N / 2 + 60) t.gap = 0;        // 中间一段不停地送，把它灌满
            todo.put(t);
        end
        fork
            wait (sb.n_out + sb.errors >= N);
            repeat (20 * N) @(posedge clk);
        join_any
        repeat (5) @(posedge clk);
        $display("核对 %0d 笔，覆盖率 %0.0f%%", sb.n_out, sb.cg.get_inst_coverage());
        if (sb.errors != 0 || sb.n_out != N)
            $fatal(1, "FAIL  tb_class：错 %0d 处，出来 %0d 笔，应当 %0d", sb.errors, sb.n_out, N);
        $display("PASS  tb_class");
        $finish;
    end
endmodule
