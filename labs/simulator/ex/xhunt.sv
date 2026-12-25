// 练习 xhunt：脉冲展宽器。trig 来一个周期，y 就高 4 个周期；wide 为 1 时高 8 个周期。
// wide 由 set 写入：set 为 1 的周期，把 want_wide 存进 wide。count 数一共展宽过几次。
//
// RTL 仿真通过，换成综合出来的网表就不对了。找出原因，改这个文件，让三种仿真都通过。
// 提示一句：这里有两只没有复位的寄存器，只有一只是错的。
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
        if (set) wide <= want_wide;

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
