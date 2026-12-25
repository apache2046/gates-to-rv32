// @title extern 方法写在类外面；local / protected 成员
module tb;
    `include "check.svh"
    class counter;
        local int n;
        protected int step = 2;
        extern function new(int start);
        extern virtual function int next();
    endclass
    function counter::new(int start);
        n = start;
    endfunction
    function int counter::next();
        n += step;
        return n;
    endfunction
    class fast extends counter;
        function new();
            super.new(100);
            step = 10;                               // protected：子类里看得见
        endfunction
    endclass
    fast f;
    initial begin
        f = new;
        void'(f.next());
        `CHECK(f.next(), 120)
        `DONE
    end
endmodule
