`timescale 1ns/1ps
module tb_hazard;
    logic    a = 1, b = 1, s = 1;
    wire     y;
    int      dips = 0;
    realtime t_fall, width;

    hazard dut (.*);

    always @(negedge y) begin dips++; t_fall = $realtime; end
    always @(posedge y) if (dips > 0) width = $realtime - t_fall;

    initial begin
        $dumpfile("build/hazard.vcd");
        $dumpvars(0, tb_hazard);
        #10 s = 0;                  // a = b = 1：按真值表，y 应该一直是 1
        #10 s = 1;
        #10;
        if (y !== 1'b1) $fatal(1, "hazard：稳定之后 y 应为 1，实际 %b", y);
        if (dips != 1)  $fatal(1, "hazard：预期 y 恰好掉下去一次，实际 %0d 次", dips);
        $display("PASS  hazard：a = b = 1，s 从 1 变 0 时 y 掉下去了 %0d 次，宽 %0.1f ns；s 从 0 变 1 时没有", dips, width);
        $finish;
    end
endmodule
