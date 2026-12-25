// 文件开头关掉“自动补一根线”
`default_nettype none
module typo (
    input  wire logic       sel,
    input  wire logic [7:0] a,
    input  wire logic [7:0] b,
    output      logic [7:0] y
);
    mux2 u (.a(a), .b(b), .sel(sel), .y(y));
endmodule
`default_nettype wire
