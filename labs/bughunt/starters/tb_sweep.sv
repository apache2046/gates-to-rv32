// 扫描法的例子：不去算“哪个周期正好撞上”，而是每个时刻都试一次。
// 扫的是“启动以后第几个周期停下”。不管停在哪个周期，停下以后 COUNT 都不许再动，
// pwm 都得是 0（S7、S11）。
`timescale 1ns/1ps
module tb_sweep;
    logic        clk = 1'b0, rst = 1'b0, we = 1'b0, cap = 1'b0;
    logic [2:0]  addr = 3'd0;
    logic [15:0] wdata = 16'd0, rdata, held;
    logic        pwm, irq;

    ptimer dut (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                .rdata(rdata), .cap(cap), .pwm(pwm), .irq(irq));
    always #5 clk = ~clk;

    localparam logic [2:0] CTRL = 3'd0, PRESC = 3'd1, PERIOD = 3'd2, CMP = 3'd3,
                           COUNT = 3'd4;

    task automatic wr(input logic [2:0] a, input logic [15:0] d);
        we = 1'b1; addr = a; wdata = d;
        @(negedge clk);
        we = 1'b0;
    endtask

    initial begin
        // 一圈是 4 个节拍、8 个周期，扫 12 个周期，每种时刻都会碰到
        for (int d = 0; d < 12; d++) begin
            rst = 1'b1; @(negedge clk); rst = 1'b0;
            wr(PRESC, 16'd1); wr(PERIOD, 16'd3); wr(CMP, 16'd2);
            wr(CTRL, 16'h0001);
            repeat (d) @(negedge clk);      // 等 d 个周期
            wr(CTRL, 16'h0000);             // 停：有时撞上节拍，有时撞上回零
            addr = COUNT; #0.1 held = rdata;
            repeat (5) begin
                @(negedge clk); #0.1;
                if (rdata !== held || pwm !== 1'b0) begin
                    $display("FAIL  sweep：等 %0d 个周期后停下，", d,
                             "COUNT 从 %0d 变成 %0d，pwm = %b", held, rdata, pwm);
                    $fatal(1);
                end
            end
        end
        $display("PASS  sweep：12 个时刻都试过了");
        $finish;
    end
endmodule
