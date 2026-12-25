// 练习 pressure：每次只许 300 笔，要把 40 个覆盖仓全部碰到，还要抓住六个有错的 FIFO。
// 可以做的事：
//   改 my_scene 的约束（它继承了 scene 的三条约束，用同样的名字再写一条就能换掉原来的）；
//   给写入和读出两侧各配一种场景；
//   写一个 txn 的子类当 generator 的蓝图，改变数据的分布。
// 不许改 tb/ 下的文件。
package pressure_pkg;
    import fifo_pkg::*;

    class my_scene extends scene;
    endclass

    class my_test extends base_test;
        virtual function void tune();            // e 是已经搭好的环境，还没有开始跑
            my_scene s = new;
            e.gen_in.sc = s;
        endfunction
    endclass
endpackage
