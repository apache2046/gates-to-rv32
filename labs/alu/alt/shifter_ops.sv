// 移位器的另一种写法：三个移位运算符各写各的，最后选一个
module shifter (
    input  logic [31:0] d,
    input  logic [4:0]  shamt,
    input  logic        left,
    input  logic        arith,
    output logic [31:0] y
);
    always_comb begin
        if (left)       y = d << shamt;
        else if (arith) y = $signed(d) >>> shamt;
        else            y = d >> shamt;
    end
endmodule
