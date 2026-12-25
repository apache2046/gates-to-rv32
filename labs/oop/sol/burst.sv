// 练习 burst 的参考答案
package burst_pkg;
    class burst;
        rand bit [15:0] addr;
        rand bit [4:0]  len;
        rand bit        write;

        constraint c_align { addr[1:0] == 2'b00; }
        constraint c_len   { len dist {1 := 50, [2:16] :/ 50}; }
        // 块内偏移加上总长度不超过 256。4 和 256 是 32 位的常数，整个式子都按 32 位算，和不会绕回去
        constraint c_block { addr[7:0] + len * 4 <= 256; }
        constraint c_write { write -> len <= 8; }
        // 先定长度再定其他的，dist 说好的一半才不会被别的约束带偏
        constraint c_order { solve len before addr, write; }
    endclass
endpackage
