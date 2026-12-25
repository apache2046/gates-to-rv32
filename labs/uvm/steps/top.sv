// 七个小步骤编译成同一个程序，用命令行 +UVM_TESTNAME= 选其中一个来跑。
`timescale 1ns/1ns
`include "uvm_macros.svh"

interface wire_if (input logic clk);             // 第四步 config 用到的一小束信号
    logic [7:0] data;
endinterface

package steps_pkg;
    import uvm_pkg::*;
    `include "hello.svh"
    `include "report.svh"
    `include "phases.svh"
    `include "factory.svh"
    `include "config.svh"
    `include "tlm.svh"
    `include "seq.svh"
endpackage

module top;
    import uvm_pkg::*;
    import steps_pkg::*;

    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire_if bus (.clk(clk));

    initial begin
        uvm_config_db #(virtual wire_if)::set(null, "uvm_test_top.*", "vif", bus);
        run_test();                              // 造哪个测试，由命令行决定
    end
    `include "verdict.svh"
endmodule
