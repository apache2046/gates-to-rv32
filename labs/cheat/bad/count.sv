// 想让 y 每拍加一
module count_bad (
    input  logic       en,
    output logic [3:0] y
);
    assign y = en ? y + 4'd1 : 4'd0;
endmodule
