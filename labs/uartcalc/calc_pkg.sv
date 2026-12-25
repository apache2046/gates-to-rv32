// 串口计算器的公共约定：模块之间传的两样东西长什么样
package calc_pkg;
    typedef enum logic [1:0] {OP_ADD, OP_SUB, OP_MUL, OP_DIV} op_t;

    typedef enum logic [1:0] {
        OK,                     // 能算
        BAD_TEXT,               // 看不懂：回答 ?
        TOO_BIG,                // 有一个数超过 65535：回答 !
        DIV_ZERO                // 除以 0：回答 /
    } status_t;

    // 解析完的一道题
    typedef struct packed {
        status_t     status;    // 不是 OK 的时候，下面三项没有意义
        op_t         op;
        logic [15:0] a;
        logic [15:0] b;
    } job_t;

    // 算完的结果
    typedef struct packed {
        status_t     status;
        logic        neg;       // 负数
        logic [31:0] mag;       // 绝对值
    } result_t;
endpackage
