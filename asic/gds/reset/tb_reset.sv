// 给 por 通电，看归它管的寄存器有没有被清零。
// 仿 RTL 时通电一次；仿网表时，触发器上电可能停在的每一种状态都试一遍（powerup.svh 由 tools/gds_reset.py 照网表生成）。
`timescale 1ns/1ps
module tb_reset;
    logic clk = 1'b0, rst_pin_n = 1'b1, rst;

`ifdef HAS_PIN
    por dut (.clk, .rst_pin_n, .rst);
`else
    por dut (.clk, .rst);
`endif

    logic [7:0] work;                                   // 归它管的寄存器：上电时里面是垃圾
    always @(posedge clk) work <= rst ? 8'd0 : work + 8'd1;

`ifdef STATES
    `include "powerup.svh"
`else
    localparam int STATES = 1;
    task powerup(input int v); endtask
`endif

    int held, unknown;                                  // 复位有效了几个周期；rst 是 x 的有几个周期

    initial begin
        for (int v = 0; v < STATES; v++) begin
            #1 powerup(v);
            rst_pin_n = 1'b0;                           // 有引脚的那一种：上电时外面的电路把它拉在 0
            work = 8'hA5;
            held = 0;
            unknown = 0;
            for (int k = 0; k < 40; k++) begin
                if (k == 5) rst_pin_n = 1'b1;           // 等 5 个周期，电源和时钟都稳了，才放开
                #4 clk = 1'b1;
                if (rst === 1'b1) held++;
                if (^rst === 1'bx) unknown++;
                #5 clk = 1'b0;
                #1;
            end
            $display("STATE %0d HELD %0d UNKNOWN %0d WORK %h", v, held, unknown, work);
        end
        $finish;
    end
endmodule
