// 练习 pressure 的参考答案
package pressure_pkg;
    import fifo_pkg::*;

    // 不靠运气：两侧照着同一张“节目单”走，一侧快、一侧慢，轮流来，队列就会反复装满又放空
    class my_scene extends scene;
        bit       is_out;                        // 0：写入侧；1：读出侧
        bit [1:0] turn = 0;                      // 轮到节目单上的第几个

        function new(bit is_out);
            this.is_out = is_out;
        endfunction

        function void pre_randomize();           // 求解之前自动调用
            turn++;
        endfunction

        constraint c_len   { len inside {[18:22]}; }
        constraint c_rate  {
            turn == 1 -> max_gap == (is_out ? 5'd20 : 5'd0);         // 写得快、读得慢：装满
            turn == 2 -> max_gap == (is_out ? 5'd0 : 5'd20);         // 反过来：放空
            turn == 3 -> max_gap inside {[3:8]};                     // 不快不慢
            turn == 0 -> max_gap inside {0, 1};                      // 都很快
        }
        constraint c_short { }                   // 父类的这一条用不着了，换成空的
    endclass

    class my_test extends base_test;
        virtual function void tune();
            my_scene   a = new(0), b = new(1);
            corner_txn c = new;
            e.gen_in.sc        = a;
            e.gen_out.sc       = b;
            e.gen_in.blueprint = c;              // 多送 00 和 FF
        endfunction
    endclass
endpackage
