// 工具：Yosys
// 现象：不认
// 说明：`$bits(类型名)`
// 改法：声明一个这种类型的信号，对信号用 `$bits`；或者把位宽写成参数
module t (input logic [5:0] a, output logic [5:0] y);
    typedef struct packed { logic [1:0] op; logic [3:0] rd; } ins_t;
    localparam int W = $bits(ins_t);
    logic [W-1:0] n;
    assign n = ~a;
    assign y = n;
endmodule
