// @title 参数化的类 class #(type T, int N)
module tb;
    `include "check.svh"
    class stack #(type T = int, int DEPTH = 4);
        T q [$];
        function bit push(T x);
            if (q.size() >= DEPTH) return 0;
            q.push_back(x);
            return 1;
        endfunction
        function T pop();
            return q.pop_back();
        endfunction
    endclass
    typedef stack #(logic [7:0], 2) byte_stack;
    byte_stack      b;
    stack #(string) s;
    string          t;
    initial begin
        b = new; s = new;
        void'(b.push(8'h11));
        void'(b.push(8'h22));
        `CHECK(b.push(8'h33), 1'b0)                  // 深度 2，放不下第三个
        `CHECK(b.pop(), 8'h22)
        void'(s.push("hi"));
        t = s.pop();
        `CHECKS(t, "hi")
        `DONE
    end
endmodule
