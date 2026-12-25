// 一个方向上的来回走：每来一个 step 走一个像素，走到头就掉头。横竖两个方向各用一个。
module bounce #(
    parameter logic [9:0] LAST  = 10'd448,         // 能走到的最远处：屏幕的宽减去招牌的宽
    parameter logic [9:0] START = 10'd0
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       step,
    output logic [9:0] pos,
    output logic       hit                         // 这一步撞到了边
);
    logic back;                                    // 正在往回走

    assign hit = step && (back ? pos == 10'd0 : pos == LAST);

    always_ff @(posedge clk) begin
        if (rst) begin
            pos  <= START;
            back <= 1'b0;
        end else if (step) begin
            back <= back ^ hit;                    // 撞到就掉头，这一步已经朝新方向走
            pos  <= (back ^ hit) ? pos - 10'd1 : pos + 10'd1;
        end
    end
endmodule
