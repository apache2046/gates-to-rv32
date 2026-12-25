// 寄存器组的测试台，RTL 和门级网表共用。每个周期有 PCT% 的机会写一个随机的字，和测试台里的副本对照。
`timescale 1ns/1ps
`ifndef GATE
`define GATE 0
`endif
`ifndef PCT
`define PCT 50
`endif
module tb_bank;
    logic        clk = 1'b0, we = 1'b0;
    logic [2:0]  waddr = 3'd0, raddr = 3'd0;
    logic [31:0] wdata = 32'd0, rdata, copy [8];
    int          bad = 0, writes = 0, seed = 7;
    string       vcd;

`ifdef NET
    bank dut (.*);
`else
    bank #(.GATE(`GATE)) dut (.*);
`endif
    always #10 clk = ~clk;

    initial begin
        void'($urandom(seed));
        for (int n = 0; n < 620; n++) begin
            @(negedge clk);                                // 输入在时钟为低的时候换：时钟门控单元要求使能在上升沿之前到
            if (n >= 9) begin
                #1;
                if (rdata !== copy[raddr]) begin bad++; if (bad < 4) $display("第 %0d 个周期：第 %0d 个字读到 %h，应当是 %h", n, raddr, rdata, copy[raddr]); end
            end
            if (n == 20 && $value$plusargs("vcd=%s", vcd)) begin $dumpfile(vcd); $dumpvars(1, dut); end
            we    = (n < 8) ? 1'b1 : ($urandom_range(99) < `PCT);
            waddr = (n < 8) ? 3'(n) : 3'($urandom);
            raddr = 3'($urandom);
            wdata = $urandom;
            if (we) begin copy[waddr] = wdata; writes++; end
            // 先读的地址要等写完那个沿才看得到新值；这里在下一个下降沿检查，已经过了那个沿
        end
        if (bad == 0) $display("PASS  bank：GATE = %0d，写了 %0d 次", `GATE, writes);
        else          $display("FAIL  bank：错了 %0d 次", bad);
        $finish(0);
    end
endmodule
