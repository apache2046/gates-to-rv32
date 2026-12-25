// @title 静态成员 static 与 类名::名字
module tb;
    `include "check.svh"
    class item;
        static int made = 0;                         // 全类只有一份
        int id;
        function new();
            id = made++;
        endfunction
        static function int count();
            return made;
        endfunction
    endclass
    class cfg;                                       // “只此一份”的对象
        static local cfg one;
        int level = 3;
        static function cfg get();
            if (one == null) one = new;
            return one;
        endfunction
    endclass
    item a, b;
    cfg  c;
    initial begin
        a = new; b = new;
        `CHECK(b.id, 1) `CHECK(item::count(), 2) `CHECK(item::made, 2)
        c = cfg::get();
        c.level = 9;
        c = cfg::get();
        `CHECK(c.level, 9)
        `DONE
    end
endmodule
