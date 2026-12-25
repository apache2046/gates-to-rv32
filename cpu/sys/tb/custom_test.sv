// 测试用的自定义单元，顶替 rtl/custom_unit.sv（配置 custom_test）。
// 占位的那个太简单，试不出处理器这一侧的约定；这个会让流水线等，还有状态：
//   funct3 = 0   rd = rs1 + rs2                  当场就有结果
//   funct3 = 1   累加器 += rs1 * rs2[7:0]，rd = 新的累加器     等 0 – 7 个周期，由 rs2[2:0] 决定
//   funct3 = 2   rd = 累加器，累加器 = rs1       当场，但是改状态
// 一条被取消的指令如果也给了 start，累加器就会多加一次，下一次读它时马上露馅。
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
    logic [31:0] acc, acc_new;
    logic        busy, last;
    logic [2:0]  left;                          // 还要等几个周期
    assign bad     = funct3 > 3'd2 || funct7 != 7'd0;
    assign acc_new = acc + rs1 * {24'b0, rs2[7:0]};
    assign last    = start ? (funct3 != 3'd1 || rs2[2:0] == 3'd0) : (busy && left == 3'd1);
    assign done    = last;
    always_comb begin
        case (funct3)
            3'd0:    result = rs1 + rs2;
            3'd1:    result = acc_new;
            default: result = acc;
        endcase
        if (!last) result = ~acc;               // 没到 done 就来取结果的，拿到的是错的
    end
    always_ff @(posedge clk) begin
        if (rst) begin
            acc  <= 32'd0;
            busy <= 1'b0;
        end else begin
            if (start && !last) begin
                busy <= 1'b1;
                left <= rs2[2:0];
            end else if (busy) begin
                left <= left - 3'd1;
                if (last) busy <= 1'b0;
            end
            if (last && funct3 == 3'd1) acc <= acc_new;
            if (last && funct3 == 3'd2) acc <= rs1;
        end
    end
endmodule
