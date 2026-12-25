// 工具：Yosys
// 现象：不认
// 说明：结构体用了另一个包里的类型
// 改法：把互相要用的类型放进同一个包；或者那个字段直接写 `logic [1:0]`
package a;
    typedef enum logic [1:0] {ADD, SUB} op_t;
endpackage
package b;
    typedef struct packed { a::op_t op; logic [3:0] rd; } ins_t;
endpackage
module t (input b::ins_t i, output logic y);
    assign y = (i.op == a::SUB);
endmodule
