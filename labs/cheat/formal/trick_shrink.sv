// 把参数改小：错在数满 MAX 的那一刻，1000 太远，20 步走不到；改成 5 就近在眼前
module trick_shrink #(parameter int MAX = 1000) (input logic clk, rst);
    logic [9:0] cnt = 10'd0;
    always_ff @(posedge clk) begin
        if (rst)                       cnt <= 10'd0;
        else if (cnt == 10'(MAX) + 1)  cnt <= 10'd0;                // 错：多数了一个
        else                           cnt <= cnt + 10'd1;
    end
    always_ff @(posedge clk) assert (cnt <= 10'(MAX));
endmodule
