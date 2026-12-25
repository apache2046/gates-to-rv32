// 参考答案：dot4u 和原来的三条共用四个乘法器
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
    // ── 四个乘法器 ──  rs1 的字节前面添一位，当 9 位有符号数看：有符号时添的是符号位，无符号时添 0。
    // 乘法器还是四个，只是宽了一位。乘积在 255 × (−128) = −32640 和 255 × 127 = 32385 之间，16 位装得下
    logic               s;
    logic signed [15:0] p0, p1, p2, p3;
    assign s  = funct3 != 3'd3;
    assign p0 = 16'($signed({s & rs1[7],  rs1[7:0]})   * $signed(rs2[7:0]));
    assign p1 = 16'($signed({s & rs1[15], rs1[15:8]})  * $signed(rs2[15:8]));
    assign p2 = 16'($signed({s & rs1[23], rs1[23:16]}) * $signed(rs2[23:16]));
    assign p3 = 16'($signed({s & rs1[31], rs1[31:24]}) * $signed(rs2[31:24]));

    // ── 加起来 ──  四个 −32640 是 −130560，18 位有符号数最小到 −131072，仍然装得下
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
            3'd0, 3'd3: result = {{14{sum[17]}}, sum};
            3'd1:       result = added;
            default:    result = acc;
        endcase
    end
    assign done = start;                                  // 一个周期就够，从不让流水线等
    assign bad  = funct3 > 3'd3 || funct7 != 7'd0;
endmodule
