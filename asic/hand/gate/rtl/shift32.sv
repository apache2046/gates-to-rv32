// 32 位移位器：左移、逻辑右移、算术右移。照 cpu/common/alu.sv 的写法，三种移位各写一个运算符
module shift32 (
    input  logic [31:0] a,
    input  logic [4:0]  sh,
    input  logic        left, arith,
    output logic [31:0] y
);
    assign y = left  ? a << sh
             : arith ? 32'($signed(a) >>> sh)
             :         a >> sh;
endmodule
