// @title 虚方法 virtual：按对象的真实类型决定调用谁
module tb;
    `include "check.svh"
    class shape;
        function int plain();          return 1; endfunction
        virtual function int area();   return 0; endfunction
    endclass
    class square extends shape;
        int s = 3;
        function int plain();          return 2; endfunction
        virtual function int area();   return s * s; endfunction
    endclass
    class rect extends shape;
        int w = 2, h = 5;
        virtual function int area();   return w * h; endfunction
    endclass
    shape list [$];
    int   sum = 0;
    initial begin
        square q;
        rect   r;
        q = new; r = new;
        list.push_back(q); list.push_back(r);
        foreach (list[i]) sum += list[i].area();     // 同一句话，两种算法
        `CHECK(sum, 19)
        `CHECK(list[0].plain(), 1)                   // 不是 virtual：按handle的类型
        `DONE
    end
endmodule
