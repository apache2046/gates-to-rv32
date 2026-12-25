// 练习 xhunt 的参考答案：给 wide 加上复位。left 不用复位，因为它总是先装入、后使用
module xhunt (
    input  logic       clk,
    input  logic       rst,
    input  logic       set,
    input  logic       want_wide,
    input  logic       trig,
    output logic       y,
    output logic [3:0] count
);
    logic       wide;
    logic [2:0] left;                 // 还要高几个周期

    always_ff @(posedge clk) begin
        if (rst)      wide <= 1'b0;
        else if (set) wide <= want_wide;

        if (rst) begin
            y     <= 1'b0;
            count <= 4'd0;
        end else if (!y && trig) begin
            y     <= 1'b1;
            count <= count + 4'd1;
            if (wide) left <= 3'd7;
            else      left <= 3'd3;
        end else if (y) begin
            if (left == 3'd0) y <= 1'b0;
            left <= left - 3'd1;
        end
    end
endmodule
