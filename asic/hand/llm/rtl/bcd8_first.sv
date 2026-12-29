// 先认百位，减掉整百，剩下 0 到 99 再分两位。
module bcd8 (
    input  logic [7:0] x,
    output logic [1:0] h,
    output logic [3:0] t,
    output logic [3:0] o
);
    logic [6:0] r;
    assign h = x >= 200 ? 2'd2 : x >= 100 ? 2'd1 : 2'd0;
    assign r = 7'(x - (h == 2 ? 8'd200 : h == 1 ? 8'd100 : 8'd0));
    assign t = 4'(r / 10);
    assign o = 4'(r - t * 10);
endmodule
