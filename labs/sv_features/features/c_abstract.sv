// @title 抽象类 virtual class 与 pure virtual
module tb;
    `include "check.svh"
    virtual class driver;
        pure virtual function int send(int x);
        function int twice(int x);
            return send(x) + send(x);                // 这时还不知道 send 做什么
        endfunction
    endclass
    class plus1 extends driver;
        virtual function int send(int x); return x + 1; endfunction
    endclass
    driver d;
    plus1  p;
    initial begin
        p = new;
        d = p;
        `CHECK(d.twice(10), 22)
        `DONE
    end
endmodule
