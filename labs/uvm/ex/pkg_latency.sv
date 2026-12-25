// 练习 latency：测试已经写好。它换上你的 latency_env，最后和另一种算法得到的结果核对
`timescale 1ns/1ps
`include "uvm_macros.svh"
package ex_pkg;
    import uvm_pkg::*;
    import fifo_uvm_pkg::*;
    `include "latency.svh"

    // 另一种算法：不记每个数据，只看每个周期结束时一共写入了几个、读出了几个。
    // 两者之差是队列里的个数，它们加起来，正好等于所有数据停留周期数的总和；最长和最短，是读出那条曲线比写入那条晚多少
    class occupancy extends uvm_subscriber #(beat_t);
        `uvm_component_utils(occupancy)
        int level = 0, area = 0, pushes = 0, pops = 0;
        int ins [$], outs [$];
        function new(string name, uvm_component parent);
            super.new(name, parent);
        endfunction
        virtual function void write(beat_t t);
            level += int'(t.in_valid && t.in_ready) - int'(t.out_valid && t.out_ready);
            pushes += int'(t.in_valid && t.in_ready);
            pops   += int'(t.out_valid && t.out_ready);
            area   += level;
            ins.push_back(pushes);
            outs.push_back(pops);
        endfunction
        // 到第 i 个周期写入的，最晚过多久才全部读出
        function int longest();
            longest = 0;
            for (int i = 0; i < ins.size(); i++)
                while (i + longest < outs.size() && outs[i + longest] < ins[i]) longest++;
        endfunction
        // 到第 i 个周期读出的，最少也要多早就已经写入
        function int shortest();
            shortest = ins.size();
            for (int i = 0; i < outs.size(); i++)
                while (outs[i] > (i < shortest ? 0 : ins[i - shortest])) shortest--;
        endfunction
    endclass

    class latency_test extends base_test;
        `uvm_component_utils(latency_test)
        occupancy   occ;
        latency_env le;
        function new(string name, uvm_component parent);
            super.new(name, parent);
        endfunction
        virtual function void build_phase(uvm_phase phase);
            fifo_env::type_id::set_type_override(latency_env::get_type());
            super.build_phase(phase);
            occ = occupancy::type_id::create("occ", this);
        endfunction
        virtual function void connect_phase(uvm_phase phase);
            env.agt.mon.ap.connect(occ.analysis_export);
        endfunction
        virtual function void check_phase(uvm_phase phase);
            if ($cast(le, env) == 0 || le.lat == null) begin
                `uvm_error("EX", "env.lat 还没有造出来")
                return;
            end
            `uvm_info("EX", $sformatf("%0d 个数据，最短 %0d 个周期，最长 %0d 个，合计 %0d 个", le.lat.n, le.lat.min, le.lat.max, le.lat.total), UVM_LOW)
            if (le.lat.n != occ.pops)     `uvm_error("EX", $sformatf("个数应为 %0d", occ.pops))
            if (le.lat.total != occ.area) `uvm_error("EX", $sformatf("合计应为 %0d 个周期", occ.area))
            if (le.lat.min != occ.shortest()) `uvm_error("EX", $sformatf("最短应为 %0d 个周期", occ.shortest()))
            if (le.lat.max != occ.longest())  `uvm_error("EX", $sformatf("最长应为 %0d 个周期", occ.longest()))
        endfunction
    endclass
endpackage
