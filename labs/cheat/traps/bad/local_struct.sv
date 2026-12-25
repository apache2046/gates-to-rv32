// 工具：Yosys
// 现象：只警告
// 说明：过程块里声明的结构体变量，被当成一根 1 位的线，做出来的电路是错的
// 改法：声明挪到模块里，过程块外面
module t (input logic [7:0] a, output logic [3:0] y);
    typedef struct packed { logic [3:0] hi; logic [3:0] lo; } pair_t;
    always_comb begin
        pair_t p;
        p = a;
        y = p.hi;
    end
endmodule
