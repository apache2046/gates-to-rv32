// 自检用：八位累加器，看带触发器的网表能不能证明等价
module acc8 (
    input  logic       clk,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_ff @(posedge clk) q <= q + d;
endmodule
