// 编号要几位，数到要几位：$clog2(N) 和 $clog2(N + 1)
module clog2;
    initial begin
        $display("     N   $clog2(N)   最大的编号 N-1   $clog2(N+1)");
        for (int n = 1; n <= 17; n++)
            if (n <= 5 || n == 8 || n == 9 || n >= 16)
                $display("%6d %9d %16d %13d", n, $clog2(n), n - 1, $clog2(n + 1));
        $finish;
    end
endmodule
