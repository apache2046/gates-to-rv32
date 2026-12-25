// 写错的版本：和正确的那一份只差一处
// 自定义指令的执行单元：4 对 8 位有符号数的点积。
// opcode custom-0，R 型。core_sys 的 CUSTOM = 1 时才有它。
//
// ai、bi 是 rs1、rs2 的第 i 个字节，当有符号数看；funct7 一律是 0。
//   funct3   写作                   做什么
//     0      dot4  rd, rs1, rs2    rd = a0·b0 + a1·b1 + a2·b2 + a3·b3
//     1      dot4a rd, rs1, rs2    累加器 += 上面那个和；rd = 新的累加器
//     2      accx  rd, rs1         rd = 累加器，累加器 = rs1。
//                                  装初值、取结果、中断时保存和恢复，都靠它
//
// 想换成别的功能，只改这一个文件（以及 ISS 那边的 tb/custom_model.h），处理器本身不用动。
// 和处理器的约定：
//   · 单元在 M 段工作，也就是提交点。给了 start 的指令一定会退休：中断、猜错在这之前都处理完了。
//     所以单元可以放心地改自己的状态（比如累加器），不需要“取消”或“提交”信号。
//   · start 是一个周期的脉冲。从这个周期到 done 为止，funct3、funct7、rs1、rs2 都保持不变。
//   · done 可以和 start 在同一个周期，也可以晚任意多个周期，流水线会停下来等。
//     result 只需要在 done 的那个周期有效。上一条 done 之前不会有新的 start。
//   · bad = 1：不认识这条指令，引发非法指令异常，不给 start。它只能由 funct3、funct7 决定。
//   · 状态不会随着中断自动保存。handler 或别的程序也要用它的话，
//     单元得提供读出、写回状态的指令。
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
        else if (funct3 == 3'd1)          acc <= added;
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
