// 派活的一方接上 gcd，看三个结果加起来对不对。应当是 6 + 25 + 1 = 32
//   make sim-caller                                        done 只高一个周期
//   make sim-caller PLUS=+nap=40                           派出去之后，过 40 个周期才回头看
//   make sim-caller GCD=alt/gcd_hold.sv                    done 一直高到下一次 start
//   make sim-caller GCD=alt/gcd_4phase.sv DUT=alt/caller_4phase.sv    互相等
`timescale 1ns/1ps
module tb_caller;
    logic        clk = 1'b0, rst = 1'b1;
    logic [7:0]  nap = 8'd0;
    logic        start, busy, done, finished;
    logic [15:0] a, b, g, sum;
    int          cycles = 0, got = 0, was;

    caller dut   (.clk, .rst, .nap, .start, .a, .b, .done, .g, .finished, .sum);
    gcd    u_gcd (.clk, .rst, .start, .a, .b, .busy, .done, .g);

    always #5 clk = ~clk;

    initial begin
        void'($value$plusargs("nap=%d", nap));
        $dumpfile("build/caller.vcd");
        $dumpvars(0, tb_caller);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        while (!finished && cycles < 500) begin
            was = int'(sum);
            @(posedge clk); #1;
            cycles++;
            if (int'(sum) != was) begin
                got++;
                $display("  第 %0d 个结果：%0d", got, int'(sum) - was);
            end
        end
        if (!finished) begin
            $display("FAIL  caller：等了 %0d 个周期，还停在第 %0d 个结果上", cycles, got + 1);
            $fatal(1);
        end
        if (sum !== 16'd32) begin
            $display("FAIL  caller：加起来是 %0d，应当是 32", sum);
            $fatal(1);
        end
        $display("PASS  caller：加起来是 32，用了 %0d 个周期", cycles);
        $finish;
    end
endmodule
