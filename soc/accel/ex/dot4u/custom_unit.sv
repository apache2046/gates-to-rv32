// 练习 dot4u：再加一条自定义指令。
//   funct3 = 3    dot4u rd, rs1, rs2    rd = Σ ai × bi，ai 是 rs1 的字节，当无符号数看；bi 是 rs2 的字节，当有符号数看
// ReLU 之后的数没有负的，用无符号的 8 位来存，256 个格子就都用上了；权重还是有符号的。
// 原来的三条指令不许受影响。下面是芯片里现在用的那一份，照它改。
module custom_unit (
    input  logic        clk,
    input  logic        rst,
    input  logic        start,
    input  logic [2:0]  funct3,
    input  logic [6:0]  funct7,
    input  logic [31:0] rs1,
    input  logic [31:0] rs2,
    output logic        done,
    output logic [31:0] result,
    output logic        bad
);
    // ── 四个乘法器 ──  一个乘积最大是 (−128) × (−128) = 2^14，16 位装得下
    logic signed [15:0] p0, p1, p2, p3;
    assign p0 = $signed(rs1[7:0])   * $signed(rs2[7:0]);
    assign p1 = $signed(rs1[15:8])  * $signed(rs2[15:8]);
    assign p2 = $signed(rs1[23:16]) * $signed(rs2[23:16]);
    assign p3 = $signed(rs1[31:24]) * $signed(rs2[31:24]);

    // ── 加起来 ──  四个 2^14 是 2^16，再加上符号，要 18 位
    logic signed [17:0] sum;
    assign sum = 18'(p0) + 18'(p1) + 18'(p2) + 18'(p3);

    // ── 累加器 ──
    logic [31:0] acc, added;
    assign added = acc + {{14{sum[17]}}, sum};
    always_ff @(posedge clk) begin
        if (rst)                          acc <= 32'd0;
        else if (start && funct3 == 3'd1) acc <= added;
        else if (start && funct3 == 3'd2) acc <= rs1;
    end

    always_comb begin
        case (funct3)
            3'd0:    result = {{14{sum[17]}}, sum};
            3'd1:    result = added;
            default: result = acc;
        endcase
    end
    assign done = start;                                  // 一个周期就够，从不让流水线等
    assign bad  = funct3 > 3'd2 || funct7 != 7'd0;
endmodule
