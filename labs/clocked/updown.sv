// 4 位加减计数器：可以装入初值；数到头就停住（饱和），不绕回去。
// 优先级写在 if 的次序里：复位 > 装入 > 计数 > 保持
module updown (
    input  logic       clk,
    input  logic       rst,
    input  logic       load,      // 为 1：把 d 装进来
    input  logic [3:0] d,
    input  logic       en,        // 为 1：数一下
    input  logic       up,        // 数的方向：1 加，0 减
    output logic [3:0] q
);
    always_ff @(posedge clk) begin
        if (rst)                             q <= 4'd0;
        else if (load)                       q <= d;
        else if (en && up  && q != 4'd15)    q <= q + 4'd1;
        else if (en && !up && q != 4'd0)     q <= q - 4'd1;
    end
endmodule
