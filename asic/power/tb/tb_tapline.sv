// 延迟线的测试台，RTL 和门级网表共用。输入在时钟上升沿之后 1 ns 换，这时时钟还是高的：使能没有锁住的话，这里会多出时钟沿。
`timescale 1ns/1ps
module tb_tapline;
    logic        clk = 1'b0, en = 1'b0;
    logic [15:0] d = 16'd0, q, line [16];
    int          bad = 0, moves = 0, seed = 3;
    string       vcd;

    tapline dut (.*);
    always #10 clk = ~clk;

    initial begin
        void'($urandom(seed));
        for (int n = 0; n < 900; n++) begin
            @(posedge clk);
            if (en) begin
                for (int i = 15; i > 0; i--) line[i] = line[i-1];
                line[0] = d;
                moves++;
            end
            if (n == 200 && $value$plusargs("vcd=%s", vcd)) begin $dumpfile(vcd); $dumpvars(1, dut); end
            #1;
            en = (n < 40) ? 1'b1 : ($urandom_range(7) == 0);
            d  = 16'($urandom);
            #8 if (moves >= 16 && q !== line[15]) begin
                bad++;
                if (bad < 4) $display("第 %0d 个周期：q = %h，应当是 %h", n, q, line[15]);
            end
        end
        if (bad == 0) $display("PASS  tapline：挪了 %0d 次", moves);
        else          $display("FAIL  tapline：错了 %0d 个周期", bad);
        $finish(0);
    end
endmodule
