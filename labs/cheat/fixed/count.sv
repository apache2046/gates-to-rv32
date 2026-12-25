// 环里必须有触发器，由它决定多久走一圈
module count (
    input  logic       clk,
    input  logic       en,
    output logic [3:0] y
);
    always_ff @(posedge clk)
        y <= en ? y + 4'd1 : 4'd0;
endmodule
