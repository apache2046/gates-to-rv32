// 手工 ALU 的译码：把操作码翻译成数据通路上的控制线。这种小而乱的逻辑交给综合工具最合适
module alu_ctl (
    input  logic [3:0] op,
    input  logic [4:0] sh,              // 移位量，b 的低 5 位
    output logic sub, x, z1, z2, cin_n, en, sgn, slt,
    output logic l, r,                  // 移位器首尾两次颠倒的选择线，两种极性
    output logic [4:0] s, sn            // 五级移位的选择线，两种极性
);
    logic shift, is_or, is_and, is_xor;
    assign shift  = !op[1] && op[0] && (op[2] || !op[3]);           // sll、srl、sra；1001 按规定当成加法
    assign slt    = !op[3] && !op[2] && op[1];                      // slt、sltu
    assign is_xor = op == alu_pkg::ALU_XOR;
    assign is_or  = op == alu_pkg::ALU_OR;
    assign is_and = op == alu_pkg::ALU_AND;

    assign sub   = op == alu_pkg::ALU_SUB || slt || is_xor;         // a ^ b = !(a ^ !b)
    assign x     = !is_or;
    assign z1    = is_xor || is_and;
    assign z2    = is_and;
    assign cin_n = !(sub || is_and);
    assign en    = !(shift || slt);
    assign sgn   = !op[0];

    // 二选一的两根选择线都是 1 时，它输出 0。
    // 不移位的时候让每一级都这样：结果不受影响，而且 a、b 再怎样变，移位器里一个门也不翻，白省下一份功耗
    assign l     = !op[2] || en;
    assign r     = op[2] || en;
    // 比较时只有首尾两级正常：中间给出 0，最后一级颠倒取反，得到 31 个 0
    assign s     = sh  | {5{!shift}};
    assign sn    = ~sh | {5{!shift}};
endmodule
