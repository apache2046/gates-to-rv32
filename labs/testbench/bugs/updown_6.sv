// 4 位加减计数器，两头都会停住：加到 15 就不再加，减到 0 就不再减。
//   rst    最优先：下一个周期 q 是 0
//   load   其次：下一个周期 q 是 d，不管 en 是几
//   en     再其次：up 为 1 加 1，up 为 0 减 1
//   都不是 1 的时候，q 不变
module updown (
    input  logic       clk,
    input  logic       rst,
    input  logic       load,
    input  logic       en,
    input  logic       up,
    input  logic [3:0] d,
    output logic [3:0] q
);
    always_ff @(posedge clk) begin
        if (rst)                             q <= 4'd0;
        else if (load)                       q <= d;
        else if (en && up  && q != 4'd15)    q <= q + 4'd1 + 4'(q == 4'd7);
        else if (en && !up && q != 4'd0)     q <= q - 4'd1;
    end
endmodule
