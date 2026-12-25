// 第四步：参数化的 class。比对的办法只写一次，比什么东西由参数决定。
module tb;
    class checker_q #(type T = int);
        static int made = 0;                             // 静态成员：这一种 class 共用一份
        T   want [$];
        int good = 0, bad = 0;

        function new();
            made++;
        endfunction

        function void expect_one(T x);
            want.push_back(x);
        endfunction

        function void got_one(T x);
            if (want.size() > 0 && want.pop_front() == x) good++;
            else                                          bad++;
        endfunction
    endclass

    typedef checker_q #(bit [7:0]) byte_checker;         // 起个名字，省得每次写参数

    byte_checker          a, b;
    checker_q #(string)   s;

    initial begin
        a = new; b = new; s = new;
        a.expect_one(8'h10); a.expect_one(8'h20);
        a.got_one(8'h10);    a.got_one(8'h21);
        s.expect_one("lw");  s.got_one("lw");
        $display("字节：对 %0d，错 %0d；字符串：对 %0d，错 %0d", a.good, a.bad, s.good, s.bad);
        $display("造过 %0d 个字节比对器，%0d 个字符串比对器", byte_checker::made, checker_q #(string)::made);
        if (a.good != 1 || a.bad != 1 || s.good != 1 || byte_checker::made != 2) $fatal(1, "FAIL  param");
        $display("PASS  param");
        $finish;
    end
endmodule
