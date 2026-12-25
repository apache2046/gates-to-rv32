// 连线时把 sel 的 l 打成了数字 1
module typo_bad (
    input  logic       sel,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    mux2 u (.a(a), .b(b), .sel(se1), .y(y));
endmodule
