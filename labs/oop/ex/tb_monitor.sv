// 练习 monitor 的 testbench：激励事先写好，每个周期应当看到什么都知道。
`timescale 1ns/1ps
interface hs_if (input logic clk);
    logic       rst, valid, ready;
    logic [7:0] data;
    clocking mon @(posedge clk);
        default input #1step;
        input rst, valid, ready, data;
    endclocking
endinterface

module tb_monitor;
    import monitor_pkg::*;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    hs_if bus (.clk(clk));

    mailbox #(record) box = new;
    hs_monitor        m;
    record            r;
    int               k = 0;
    bit [7:0]         want_d [5] = '{8'h11, 8'h22, 8'h33, 8'h44, 8'h66};
    int               want_w [5] = '{0, 2, 0, 1, 1};

    task automatic beat(input logic rst, valid, ready, input logic [7:0] data);      // 一个周期
        @(negedge clk);
        bus.rst = rst; bus.valid = valid; bus.ready = ready; bus.data = data;
    endtask

    initial begin
        bus.rst = 1'b1; bus.valid = 1'b0; bus.ready = 1'b0; bus.data = 8'h00;
        m = new(bus, box);
        fork m.run(); join_none
        beat(1, 1, 1, 8'hEE);                    // 复位期间的不算
        beat(1, 1, 0, 8'hEE);
        beat(0, 0, 1, 8'h00);
        beat(0, 1, 1, 8'h11);                    // 当场收下
        beat(0, 1, 0, 8'h22);                    // 等两个周期
        beat(0, 1, 0, 8'h22);
        beat(0, 1, 1, 8'h22);
        beat(0, 1, 1, 8'h33);                    // 紧接着又一个
        beat(0, 0, 0, 8'h00);
        beat(0, 1, 0, 8'h44);
        beat(0, 1, 1, 8'h44);
        beat(0, 1, 0, 8'h55);                    // 没被收下就撤了：违规一次
        beat(0, 0, 0, 8'h00);
        beat(0, 1, 0, 8'h65);                    // 没被收下就改数据：再违规一次
        beat(0, 1, 1, 8'h66);
        beat(0, 0, 0, 8'h00);
        beat(0, 1, 0, 8'h77);                    // 等到一半来了复位：不算违规，之后重新数起
        beat(1, 0, 0, 8'h00);
        beat(0, 0, 0, 8'h00);
        @(negedge clk);
        while (box.try_get(r) != 0) begin
            if (k >= 5 || r.data != want_d[k] || r.waited != want_w[k]) begin
                $display("FAIL  monitor：第 %0d 条记录是 %h 等了 %0d 个周期，应为 %h 等了 %0d 个周期", k + 1, r.data, r.waited,
                         k < 5 ? want_d[k] : 8'h00, k < 5 ? want_w[k] : 0);
                $fatal(1, "没有通过");
            end
            k++;
        end
        if (k != 5) begin $display("FAIL  monitor：应有 5 条记录，得到 %0d 条", k); $fatal(1, "没有通过"); end
        if (m.violations != 2) begin
            $display("FAIL  monitor：应有 2 次违规，数到 %0d 次", m.violations);
            $fatal(1, "没有通过");
        end
        $display("PASS  monitor");
        $finish;
    end
endmodule
