// 结构体类型：一捆相关的信号。packed 表示各个字段紧挨着排成一根向量
package pkt_pkg;
    typedef struct packed {
        logic       valid;                      // 先写的在高位：第 12 位
        logic [3:0] tag;                        // 第 11 – 8 位
        logic [7:0] data;                       // 第 7 – 0 位
    } pkt_t;
endpackage
