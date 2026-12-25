// 规格书里的几张波形就是这样画出来的：对正确的设计加几段简短的输入，存成 VCD。
// +fig=pwm 周期与 PWM    +fig=once 预分频与单次    +fig=buffer 生效值    +fig=capture 捕获与标志
`timescale 1ns/1ps
module tb_spec;
    logic        clk = 1'b0, rst = 1'b0, we = 1'b0, cap = 1'b0;
    logic [2:0]  addr = 3'd7;
    logic [15:0] wdata = 16'd0, rdata;
    logic        pwm, irq;

    ptimer dut (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata), .rdata(rdata), .cap(cap), .pwm(pwm), .irq(irq));
    always #5 clk = ~clk;

    localparam logic [2:0] CTRL = 3'd0, PRESC = 3'd1, PERIOD = 3'd2, CMP = 3'd3, FLAG = 3'd6, NONE = 3'd7;

    task automatic wr(input logic [2:0] a, input logic [15:0] d);
        we = 1'b1; addr = a; wdata = d;
        @(negedge clk);
        we = 1'b0; addr = NONE; wdata = 16'd0;
    endtask
    task automatic cyc(input int n);
        repeat (n) @(negedge clk);
    endtask

    string fig;
    initial begin
        if (!$value$plusargs("fig=%s", fig)) fig = "pwm";
        $dumpfile({"build/spec_", fig, ".vcd"});
        $dumpvars(0, tb_spec);
        rst = 1'b1; @(negedge clk); rst = 1'b0;     // 10 ns 时复位结束
        case (fig)
            "pwm": begin                            // PERIOD = 4，CMP = 2
                wr(PERIOD, 16'd4); wr(CMP, 16'd2); wr(CTRL, 16'h0011);
                cyc(7); wr(FLAG, 16'd1); cyc(6);
            end
            "once": begin                           // PRESC = 2，PERIOD = 2，CMP = 1，单次
                wr(PRESC, 16'd2); wr(PERIOD, 16'd2); wr(CMP, 16'd1); wr(CTRL, 16'h0003);
                cyc(13);
            end
            "buffer": begin                         // 跑到一半改 CMP；再在回零的那个沿上改一次
                wr(PERIOD, 16'd4); wr(CMP, 16'd1); wr(CTRL, 16'h0001);
                cyc(1); wr(CMP, 16'd3); cyc(7); wr(CMP, 16'd2); cyc(5);
            end
            "capture": begin
                wr(CTRL, 16'h0001);
                cyc(3); cap = 1'b1; cyc(2); cap = 1'b0; cyc(1);
                cap = 1'b1; cyc(1); cap = 1'b0; cyc(1);
                wr(FLAG, 16'h0006); cyc(1);
                cap = 1'b1; cyc(1); cap = 1'b0; cyc(2);
            end
            default: $fatal(1, "没有这张图：%s", fig);
        endcase
        $display("PASS  spec：写了 build/spec_%s.vcd，到 %0d ns", fig, $time);
        $finish(0);
    end
endmodule
