// 练习 vcdout 的标准答案由这份 SystemVerilog 给出：带复位和使能的计数器，数到 9 绕回 0
`timescale 1ns/1ns
module tb_vcdref;
    logic       clk = 1'b0;
    logic       rst, en;
    logic [3:0] q;
    logic       last;

    always #5 clk = ~clk;

    always_ff @(posedge clk) begin
        if (rst)     q <= 4'd0;
        else if (en) q <= last ? 4'd0 : q + 4'd1;
    end

    always_comb last = (q == 4'd9);

    initial begin
        rst = 1'b1;
        en  = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (30) begin
            @(negedge clk);
            en = ~en;
        end
        en = 1'b1;
        repeat (2) @(negedge clk);
        rst = 1'b1;                     // en 还是 1，q 是 7：复位应当优先
        @(negedge clk);
        rst = 1'b0;
    end

    initial begin
        $dumpfile("build/vcdref.vcd");
        $dumpvars(0, tb_vcdref);
        #450 $finish(0);
    end
endmodule
