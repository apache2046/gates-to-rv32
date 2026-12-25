// randomize() 一次要多久？同样是产生一个间隔和一个字节，几种写法各做 n 次，由 cost.py 计时：make cost
`timescale 1ns/1ns
package kinds;
    class free_t;                                        // 没有约束：每个变量直接填上随机数
        rand bit [7:0] data;
        rand bit [4:0] gap;
    endclass

    class post_t;                                        // 没有约束，间隔由骰子换算（分层环境里的写法）
        rand bit [7:0] data, dice;
        bit [4:0]      gap;
        function void post_randomize();
            gap = 5'(dice % 4);
        endfunction
    endclass

    class range_t;                                       // 一条范围约束
        rand bit [7:0] data;
        rand bit [4:0] gap;
        bit [4:0]      top = 3;
        constraint c { gap <= top; }
    endclass

    class dist_t;                                        // 两条带权重的约束
        rand bit [7:0] data;
        rand bit [4:0] gap;
        constraint c_gap  { gap dist {0 := 4, [1:3] := 1, [12:20] :/ 3}; }
        constraint c_data { data dist {8'h00 := 3, 8'hFF := 3, [8'h01:8'hFE] :/ 2}; }
    endclass
endpackage

module tb;
    import kinds::*;
    free_t  f = new;
    post_t  p = new;
    range_t r = new;
    dist_t  d = new;
    string  kind = "free";
    int     n = 1000;
    int     ok = 0;

    initial begin
        void'($value$plusargs("kind=%s", kind));
        void'($value$plusargs("n=%d", n));
        for (int i = 0; i < n; i++)
            case (kind)
                "free":  ok += f.randomize();
                "post":  ok += p.randomize();
                "range": ok += r.randomize();
                "knob":  begin r.top = 5'(1 + i % 20); ok += r.randomize(); end      // 约束里的旋钮每次都变
                "with":  ok += f.randomize() with { gap <= 3; };
                "dist":  ok += d.randomize();
                default: $fatal(1, "没有这一种：%s", kind);
            endcase
        if (ok != n) $fatal(1, "FAIL  %s：%0d 次里只有 %0d 次成功", kind, n, ok);
        $finish;
    end
endmodule
