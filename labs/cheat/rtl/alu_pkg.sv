// 包：几个模块共用的类型和常数放在一处。编译时要排在用到它的文件前面
package alu_pkg;
    localparam int W = 8;                       // 位宽改这一处，用到它的地方都跟着变

    typedef enum logic [1:0] {OP_ADD, OP_SUB, OP_AND, OP_OR} op_t;
endpackage
