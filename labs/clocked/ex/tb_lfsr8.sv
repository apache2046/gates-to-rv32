// lfsr8 的测试台：每个周期和这里另外算的下一个值比一次；
// 从复位值出发走一圈，应当恰好经过 255 个不同的非零状态才回到起点
`timescale 1ns/1ps
module tb_lfsr8;
    logic       clk = 1'b0;
    logic       rst;
    logic [7:0] q, start, want;
    bit         seen [256];

    lfsr8 dut (.clk(clk), .rst(rst), .q(q));

    always #5 clk = ~clk;

    initial begin
        rst = 1'b1;
        @(posedge clk); #1;
        if ($isunknown(q)) begin
            $display("FAIL  lfsr8：复位之后 q=%b，还是不确定的值。复位的那一行写了吗？", q);
            $fatal(1);
        end
        if (q === 8'h00) begin
            $display("FAIL  lfsr8：复位之后 q=%h。全 0 移来移去还是全 0，换一个复位值", q);
            $fatal(1);
        end
        start = q;
        @(negedge clk); rst = 1'b0;
        for (int i = 1; i <= 255; i++) begin
            seen[q] = 1'b1;
            want = {q[6:0], ^(q & 8'b1011_1000)};      // 第 7、5、4、3 位的异或
            @(posedge clk); #1;
            if (q !== want) begin
                $display("FAIL  lfsr8：第 %0d 个周期 q=%h，应当是 %h", i, q, want);
                $fatal(1);
            end
            if (i < 255 && seen[q]) begin
                $display("FAIL  lfsr8：第 %0d 个周期就转回来了，应当走满 255 个", i);
                $fatal(1);
            end
        end
        if (q !== start) begin
            $display("FAIL  lfsr8：255 个周期之后没有回到起点");
            $fatal(1);
        end
        $display("PASS  lfsr8：255 个非零状态各出现一次，然后回到起点");
        $finish;
    end
endmodule
