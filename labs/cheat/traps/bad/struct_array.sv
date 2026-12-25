// 工具：Yosys
// 现象：只警告
// 说明：结构体的数组，选一项再取字段 `m[2].lo`：它把整串当成一个没有声明过的名字。下标是变量时，直接报错
// 改法：先把那一项取到一个结构体信号里，再取字段
module t (input logic [63:0] x, output logic [7:0] y);
    typedef struct packed { logic [7:0] hi, lo; } pair_t;
    pair_t [3:0] m;
    assign m = x;
    assign y = m[2].lo;
endmodule
