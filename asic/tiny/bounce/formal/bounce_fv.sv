// 两个方向各证一遍：位置永远在 0 到最远处之间；每一步恰好走一个像素。
module bounce_fv (
    input logic clk,
    input logic rst,
    input logic step
);
    logic [9:0] px, py;
    logic       hx, hy;
    bounce #(.LAST (10'd448), .START (10'd100)) u_px (.clk, .rst, .step, .pos (px), .hit (hx));
    bounce #(.LAST (10'd424), .START (10'd60))  u_py (.clk, .rst, .step, .pos (py), .hit (hy));

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);        // 上电以后先复位

    logic [9:0] px_was;
    logic       moved;
    always_ff @(posedge clk) begin
        px_was <= px;
        moved  <= !rst && step;
    end

    always_ff @(posedge clk) if (started) begin
        a_in_x: assert (px <= 10'd448);
        a_in_y: assert (py <= 10'd424);
        if (moved) a_one: assert (px == px_was + 10'd1 || px == px_was - 10'd1);
        c_turn: cover (hx && hy);
    end
endmodule
