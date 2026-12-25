// 倒计时器的总线和中断线
`timescale 1ns/1ps
interface tmr_if (input logic clk);
    logic        rst;
    logic        req_valid, req_ready, req_write;
    logic [4:0]  req_addr;
    logic [31:0] req_wdata;
    logic        rsp_valid;
    logic [31:0] rsp_rdata;
    logic        irq;

    clocking drv @(posedge clk);
        default input #1step output #1;
        output rst, req_valid, req_write, req_addr, req_wdata;
        input  req_ready, rsp_valid, rsp_rdata;
    endclocking

    clocking mon @(posedge clk);
        default input #1step;
        input rst, req_valid, req_ready, req_write, req_addr, req_wdata, rsp_valid, rsp_rdata, irq;
    endclocking
endinterface
