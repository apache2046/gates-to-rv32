`timescale 1ns/1ps
module tb_tmr;
    import uvm_pkg::*;
    import tmr_uvm_pkg::*;

    logic clk = 1'b0;
    always #5 clk = ~clk;

    tmr_if bus (.clk(clk));

    tmr dut (
        .clk(clk), .rst(bus.rst),
        .req_valid(bus.req_valid), .req_ready(bus.req_ready), .req_write(bus.req_write),
        .req_addr (bus.req_addr),  .req_wdata(bus.req_wdata),
        .rsp_valid(bus.rsp_valid), .rsp_rdata(bus.rsp_rdata), .irq(bus.irq)
    );

    initial begin
        uvm_config_db #(virtual tmr_if)::set(null, "uvm_test_top.env.agt.*", "vif", bus);
        run_test();
    end
    `include "verdict.svh"
endmodule
