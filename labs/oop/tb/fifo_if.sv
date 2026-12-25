// FIFO 两侧的信号收成一束，再给出两种看法：drv 给 driver 用，mon 给 monitor 用。
`timescale 1ns/1ps
interface fifo_if (input logic clk);
    logic       rst;
    logic       in_valid, in_ready;
    logic [7:0] in_data;
    logic       out_valid, out_ready;
    logic [7:0] out_data;

    // 驱动：读到的是时钟沿之前的值，写出去的在时钟沿之后 1 ns 才改变
    clocking drv @(posedge clk);
        default input #1step output #1;
        output rst, in_valid, in_data, out_ready;
        input  in_ready, out_valid;
    endclocking

    // 监视：只看，不动
    clocking mon @(posedge clk);
        default input #1step;
        input rst, in_valid, in_ready, in_data, out_valid, out_ready, out_data;
    endclocking
endinterface
