// 练习 cmp8：处理器的分支比较器，先做 8 位的。六种条件都从同一次减法里读出来
//   cond 的编码和 RISC-V 分支指令里的一样：
//     000 相等          001 不等
//     100 有符号小于    101 有符号大于等于
//     110 无符号小于    111 无符号大于等于
//   010 和 011 没有用到，输出 0
module cmp8 (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic [2:0] cond,
    output logic       take
);
    // 唯一的一次减法。后面要是再对 a、b 用 <、>、-，综合出来就会多一条进位链，检查通不过
    logic [7:0] diff;
    logic       carry;
    assign {carry, diff} = {1'b0, a} + {1'b0, ~b} + 9'd1;

    logic eq, ltu, lt;
    assign eq  = (diff == 8'd0);
    assign ltu = ~carry;
    assign lt  = ltu;               // 不对：这是无符号的答案。改成有符号的

    always_comb begin
        case (cond)
            3'b000:  take = eq;
            // 在这里补上另外五种
            default: take = 1'b0;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, lt};    // 用上 lt 以后，把这两行删掉
endmodule
