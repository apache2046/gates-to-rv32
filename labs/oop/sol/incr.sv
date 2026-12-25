// 练习 incr 的参考答案
package incr_pkg;
    import fifo_pkg::*;

    class incr_txn extends txn;
        bit [7:0] count = 8'h00;                 // 蓝图一直是同一个对象，所以记得住

        virtual function void shape();           // randomize() 之后由父类的 post_randomize 调用
            data = count;
            count++;
        endfunction
    endclass
endpackage
