// 移位器的另一种写法：左移一套、右移一套。两种右移合用一套，差别只在补什么
module shifter (
    input  logic [31:0] d,
    input  logic [4:0]  shamt,
    input  logic        left,
    input  logic        arith,
    output logic [31:0] y
);
    logic [32:0] wide, right;                   // 前面多接一位“要补的值”，按有符号数右移，补进来的就是它
    logic [31:0] lft;

    assign wide  = {arith & d[31], d};
    assign right = $signed(wide) >>> shamt;
    assign lft   = d << shamt;
    assign y     = left ? lft : right[31:0];

    logic unused;
    assign unused = right[32];
endmodule
