// UVM 环境的全部类。scene.svh 和 coverage.svh 直接取自 ../oop/tb。
`timescale 1ns/1ps
`include "uvm_macros.svh"
package fifo_uvm_pkg;
    import uvm_pkg::*;
    `include "scene.svh"
    `include "coverage.svh"
    `include "fifo_item.svh"
    `include "fifo_seqs.svh"
    `include "fifo_agent.svh"
    `include "fifo_env.svh"
    `include "fifo_tests.svh"
endpackage
