// @title 继承 extends、super
module tb;
    `include "check.svh"
    class base;
        int a;
        function new(int a);
            this.a = a;
        endfunction
        function int total();
            return a;
        endfunction
    endclass
    class derived extends base;
        int b;
        function new(int a, int b);
            super.new(a);
            this.b = b;
        endfunction
        function int total();
            return super.total() + b;
        endfunction
    endclass
    derived d;
    initial begin
        d = new (3, 4);
        `CHECK(d.a, 3) `CHECK(d.total(), 7)
        `DONE
    end
endmodule
