// 练习 stall：测试已经写好，它把 traffic_vseq 换成你的 stall_vseq
`timescale 1ns/1ps
`include "uvm_macros.svh"
package ex_pkg;
    import uvm_pkg::*;
    import fifo_uvm_pkg::*;
    `include "stall.svh"

    class stall_test extends base_test;
        `uvm_component_utils(stall_test)
        function new(string name, uvm_component parent);
            super.new(name, parent);
        endfunction
        virtual function void build_phase(uvm_phase phase);
            super.build_phase(phase);
            traffic_vseq::type_id::set_type_override(stall_vseq::get_type());
        endfunction
        virtual function void check_phase(uvm_phase phase);
            if (env.sb.matched != n) `uvm_error("EX", $sformatf("应当对上 %0d 笔，实际 %0d 笔", n, env.sb.matched))
        endfunction
    endclass
endpackage
