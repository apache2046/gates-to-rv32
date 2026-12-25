// 逐位乘法器的“不变量”检查：算到任何一步，都应当有
//     已经加进去的 + 被乘数 × 还没处理的乘数 = a × b
// 哪个周期不成立，错就出在那个周期。每个周期都成立而最后的积不对，说明每一步都没算错，是停得太早或太晚。
//   make inv-mulseq                             make inv-mulseq DUT=bugs/mulseq_short.sv
`timescale 1ns/1ps
module tb_mulinv;
    localparam int N = 16;

    logic           clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic [N-1:0]   a = '0, b = '0;
    logic [2*N-1:0] p, good, sum;
    int             steps = 0, broken = 0, wrong = 0;

    mulseq #(.N(N)) dut (.clk, .rst, .start, .a, .b, .busy, .done, .p);

    always #5 clk = ~clk;

    always @(negedge clk) if (busy || done) begin
        steps++;
        sum = dut.acc + dut.mcand * {{N{1'b0}}, dut.mplier};
        if (sum !== good) begin
            if (broken == 0) $display("  %0t ns：不变量第一次不成立，acc=%h mcand=%h mplier=%h", $time, dut.acc, dut.mcand, dut.mplier);
            broken++;
        end
        if (done && p !== good) begin
            if (wrong == 0) $display("  %0t ns：%0d × %0d 的积不对，这时 mplier 里还剩 %b", $time, a, b, dut.mplier);
            wrong++;
        end
    end

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/mulinv.vcd");
        $dumpvars(0, tb_mulinv);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 200; i++) begin
            @(negedge clk);
            a = (i == 0) ? 16'd1 : N'($urandom);
            b = (i == 0) ? 16'h8000 : N'($urandom);
            good  = {{N{1'b0}}, a} * {{N{1'b0}}, b};
            start = 1'b1;
            @(negedge clk) start = 1'b0;
            wait (done);
            @(negedge clk);
        end
        $display("  查了 %0d 个周期：不变量不成立 %0d 次；200 个积里不对的有 %0d 个", steps, broken, wrong);
        if (broken != 0 || wrong != 0) begin
            $display("FAIL  mulseq 的不变量");
            $fatal(1);
        end
        $display("PASS  mulseq 的不变量");
        $finish;
    end
endmodule
