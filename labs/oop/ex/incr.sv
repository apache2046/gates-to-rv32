// 练习 incr：写 txn 的一个子类，让送出去的数据依次是 00、01、02 …，间隔照旧随机。不许改 tb/ 下的文件。
// generator 每次都对同一张蓝图调用 randomize()，再拷贝一份送走。所以“数到几了”可以记在蓝图自己身上。
package incr_pkg;
    import fifo_pkg::*;

    class incr_txn extends txn;
        // 在这里写
    endclass
endpackage
