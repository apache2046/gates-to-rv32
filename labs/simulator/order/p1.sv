// 第 1 段：一个进程里的 =、<=、$display、$strobe
module p1;
    int a;

    initial begin
        a = 1;
        a <= 2;
        $display("%0d", a);
        $strobe("%0d", a);
        a = 3;
        $display("%0d", a);
    end
endmodule
