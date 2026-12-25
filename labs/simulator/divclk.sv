// 分频出来的时钟，在仿真里比原来的时钟晚一步。同一个沿上，用它采样的寄存器会读到新值
`timescale 1ns/1ns
module tb_divclk;
    logic       clk = 1'b0, half = 1'b0;
    logic [3:0] d = 4'd0, by_clk = 4'd0, by_half = 4'd0;

    always #5 clk = ~clk;

    always_ff @(posedge clk) begin
        d    <= d + 4'd1;
        half <= ~half;
    end

    always_ff @(posedge clk)  if (!half) by_clk <= d;    // 用使能：half 即将变 1 的那个沿
    always_ff @(posedge half) by_half <= d;              // 用分频时钟：同一个沿

    always @(negedge clk)
        if (half) $display("%0t ns  使能采到 %0d，分频时钟采到 %0d", $time, by_clk, by_half);

    initial #60 $finish(0);
endmodule
