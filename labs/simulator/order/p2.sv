// 第 2 段：#0 和 #1 各等到什么时候
module p2;
    int b, twice;

    always_comb twice = 2 * b;

    initial begin
        #1;
        b = 4;
        $display("%0d", twice);
        #0 $display("%0d", twice);
        b <= 6;
        #0 $display("%0d", twice);
        #1 $display("%0d", twice);
    end
endmodule
