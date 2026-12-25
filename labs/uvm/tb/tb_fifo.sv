// 顶层：时钟、接口、被测电路，把接口交给配置数据库，启动。
`timescale 1ns/1ps
module tb_fifo;
    import uvm_pkg::*;
    import fifo_uvm_pkg::*;
`ifdef EX
    import ex_pkg::*;                            // 做练习时多带一个 package
`endif

    logic clk = 1'b0;
    always #5 clk = ~clk;

    fifo_if bus (.clk(clk));

    fifo #(.WIDTH(8), .DEPTH(16)) dut (
        .clk      (clk),           .rst       (bus.rst),
        .in_valid (bus.in_valid),  .in_ready  (bus.in_ready),  .in_data  (bus.in_data),
        .out_valid(bus.out_valid), .out_ready (bus.out_ready), .out_data (bus.out_data)
    );

    initial begin
        uvm_config_db #(virtual fifo_if)::set(null, "uvm_test_top.env.agt.*", "vif", bus);
        run_test();
    end
    `include "verdict.svh"
endmodule
