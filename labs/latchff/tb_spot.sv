// 找一找：d 变了四次，其中一次离时钟沿太近。波形记在 build/spot.vcd 里
`timescale 1ns/1ps
module tb_spot;
    logic d = 0, clk = 0;
    wire  q;
    int   after_b = 0;

    dff_ms dut (.d(d), .clk(clk), .q(q), .qn());

    initial begin                       // 上升沿在 20、40、60、80 ns
        #20;
        forever begin clk = 1; #10 clk = 0; #10; end
    end

    always @(q) if ($time >= 40 && $time < 60) after_b++;

    initial begin
        $dumpfile("build/spot.vcd");
        $dumpvars(0, tb_spot);
        #13  d = 1;                     // A：离 20 ns 的沿还有 7 ns
        #26  d = 0;                     // B：离 40 ns 的沿只有 1 ns
        #22  d = 1;                     // C：60 ns 的沿已经过去 1 ns
        #11  d = 0;                     // D：两个沿的正中间，来去都很快
        #3   d = 1;
        #20;
        $display("B 之后的 20 ns 里，q 翻了 %0d 次", after_b);
        if (after_b < 4 || q !== 1'b1) begin
            $display("FAIL  spot：q 没有乱翻，或者最后没有停在 1");
            $fatal(1);
        end
        $display("PASS  spot：只有 B 违反了建立时间");
        $finish;
    end
endmodule
