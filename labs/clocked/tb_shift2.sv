// shift2 的测试台：送进一串 0 和 1，q1 应当晚一个周期看到它，q2 晚两个周期。
// 发现不对先记下来，把整段走完再报，这样波形是完整的
`timescale 1ns/1ps
module tb_shift2;
    logic clk = 1'b0;
    logic d, q1, q2;
    int   bad = 0;

    shift2 dut (.clk(clk), .d(d), .q1(q1), .q2(q2));

    always #5 clk = ~clk;

    // 在下降沿送入一个 d，过一个上升沿之后核对两级寄存器
    task automatic step(input logic din, input logic want1, input logic want2);
        d = din;
        @(posedge clk); #1;
        if (q1 !== want1 || q2 !== want2) begin
            if (bad == 0)
                $display("FAIL  shift2：%0t ns，q1=%b q2=%b，应当是 q1=%b q2=%b", $time, q1, q2, want1, want2);
            bad++;
        end
        @(negedge clk);
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/shift2.vcd");
        $dumpvars(0, tb_shift2);
        d = 1'b0;
        repeat (2) @(negedge clk);       // 先走两个周期，把两级都冲成 0
        //   送入   q1    q2
        step(1'b1, 1'b1, 1'b0);          // 一个只有一个周期宽的 1
        step(1'b0, 1'b0, 1'b1);          // 它走到了第二级
        step(1'b0, 1'b0, 1'b0);          // 走出去了
        step(1'b1, 1'b1, 1'b0);
        step(1'b1, 1'b1, 1'b1);
        step(1'b0, 1'b0, 1'b1);
        step(1'b0, 1'b0, 1'b0);
        if (bad != 0) $fatal(1, "7 个周期里有 %0d 个不对，上面是第一个", bad);
        $display("PASS  shift2：q1 晚一个周期，q2 晚两个周期");
        $finish;
    end
endmodule
