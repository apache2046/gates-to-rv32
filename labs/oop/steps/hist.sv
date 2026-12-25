// 第六步：约束怎样改变概率。每种写法抽 1000 次，画直方图。加 +data 只打印数字（作图用）。
module tb;
    class uniform_t;
        rand bit [3:0] gap;
    endclass
    class dist_t;
        rand bit [3:0] gap;
        constraint c { gap dist {0 := 8, [1:3] := 2, [12:15] :/ 4}; }        // := 每个值，:/ 整段平分
    endclass
    class flag_t;                                        // flag 为 1 时 gap 只能是 0：合法的组合有 16 + 1 种
        rand bit       flag;
        rand bit [3:0] gap;
        constraint c { flag -> gap == 0; }
    endclass
    class order_t extends flag_t;
        constraint o { solve flag before gap; }          // 先掷 flag，再按它去掷 gap
    endclass

    uniform_t u;
    dist_t    d;
    flag_t    f;
    order_t   o;
    int       h [4][16];
    int       ones_f = 0, ones_o = 0;
    bit       data_only;

    function automatic void bar(string title, int k);
        $display("%s", title);
        for (int v = 0; v < 16; v++)
            if (h[k][v] > 0) begin
                $write("  gap=%2d %4d ", v, h[k][v]);
                repeat (h[k][v] / 10) $write("#");
                $display("");
            end
    endfunction

    initial begin
        data_only = $test$plusargs("data") != 0;
        u = new; d = new; f = new; o = new;
        repeat (1000) begin
            void'(u.randomize()); h[0][u.gap]++;
            void'(d.randomize()); h[1][d.gap]++;
            void'(f.randomize()); h[2][f.gap]++; ones_f += int'(f.flag);
            void'(o.randomize()); h[3][o.gap]++; ones_o += int'(o.flag);
        end
        if (data_only)
            for (int k = 0; k < 4; k++) for (int v = 0; v < 16; v++) $display("H %0d %0d %0d", k, v, h[k][v]);
        else begin
            bar("没有约束：", 0);
            bar("dist：", 1);
        end
        $display("flag -> gap == 0：1000 次里 flag 为 1 的有 %0d 次", ones_f);
        $display("再加 solve flag before gap：%0d 次", ones_o);
        if (ones_f > 120 || ones_o < 400 || ones_o > 600 || h[1][5] != 0) $fatal(1, "FAIL  hist");
        $display("PASS  hist");
        $finish;
    end
endmodule
