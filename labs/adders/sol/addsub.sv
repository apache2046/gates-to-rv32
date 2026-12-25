// 参考答案：8 位加减法器和四个标志
module addsub (
    input  logic [7:0] a, b,
    input  logic       sub,
    output logic [7:0] y,
    output logic       carry, overflow, zero, negative
);
    logic [7:0] b_eff;
    assign b_eff = b ^ {8{sub}};                                // sub 为 1 时每一位取反
    assign {carry, y} = {1'b0, a} + {1'b0, b_eff} + 9'(sub);    // sub 同时充当那个“加一”

    assign overflow = (a[7] == b_eff[7]) && (y[7] != a[7]);     // 两个加数同号，和却变了号
    assign zero     = (y == 8'd0);
    assign negative = y[7];
endmodule
