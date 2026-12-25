// 第 3 段：两个时钟沿，两只寄存器互相交换
module p3;
    logic clk = 1'b0;
    int   x = 1, y = 5;

    always_ff @(posedge clk) begin
        x <= y;
        y <= x + 1;
        $display("%0d", x);
        $strobe("%0d", y);
    end

    initial repeat (4) #5 clk = ~clk;
endmodule
