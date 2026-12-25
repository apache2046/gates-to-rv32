// @title interface class 与 implements
module tb;
    `include "check.svh"
    interface class printable;
        pure virtual function string show();
    endclass
    interface class countable;
        pure virtual function int count();
    endclass
    class pkt implements printable, countable;
        virtual function string show(); return "pkt"; endfunction
        virtual function int count();   return 3;     endfunction
    endclass
    pkt       p;
    printable a;
    countable b;
    initial begin
        p = new;
        a = p;
        b = p;
        `CHECKS(a.show(), "pkt") `CHECK(b.count(), 3)
        `DONE
    end
endmodule
