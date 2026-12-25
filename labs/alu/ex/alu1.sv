// 练习 alu1：八种带加减的运算，只准用一个加法器
//   000 a + b      001 a - b      010 b - a          011 a 的绝对值
//   100 a < b（有符号）          101 a < b（无符号）
//   110 a、b 里较小的一个        111 a、b 里较大的一个（都按有符号数比）
// 下面的写法功能全对，但是每种运算各用各的加法器。把它改成共用一个，功能不变
// 检查时会数进位单元：一个 32 位加法器大约用 32 个，超过 34 个就不通过
module alu1 (
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [2:0]  op,
    output logic [31:0] y
);
    always_comb begin
        case (op)
            3'b000:  y = a + b;
            3'b001:  y = a - b;
            3'b010:  y = b - a;
            3'b011:  y = a[31] ? -a : a;
            3'b100:  y = {31'b0, $signed(a) < $signed(b)};
            3'b101:  y = {31'b0, a < b};
            3'b110:  y = ($signed(a) < $signed(b)) ? a : b;
            default: y = ($signed(a) < $signed(b)) ? b : a;
        endcase
    end
endmodule
