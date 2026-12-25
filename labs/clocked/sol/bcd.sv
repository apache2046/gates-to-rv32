// 一位十进制计数器。en 为 1 的周期加 1，数到 9 之后回到 0
module bcd (
    input  logic       clk,
    input  logic       rst,
    input  logic       en,
    output logic [3:0] q,
    output logic       carry
);
    always_ff @(posedge clk) begin
        if (rst) begin
            q <= 4'd0;
        end else if (en) begin
            if (q == 4'd9) q <= 4'd0;
            else           q <= q + 4'd1;
        end
    end

    assign carry = en && (q == 4'd9);    // 要带上 en：停在 9 不动的时候，高一位不该加
endmodule
