// 从复位开始：不说，求解器就会从随便哪个状态开始，包括根本走不到的
module trick_reset (input logic clk, rst, en);
    logic [3:0] cnt;
    always_ff @(posedge clk) begin
        if (rst)     cnt <= 4'd0;
        else if (en) cnt <= (cnt == 4'd9) ? 4'd0 : cnt + 4'd1;
    end
`ifdef FIX
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);
`endif
    always_ff @(posedge clk) if (!rst) assert (cnt <= 4'd9);
endmodule
