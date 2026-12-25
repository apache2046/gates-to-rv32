// 延迟线：q 是 64 个周期之前的 d。64 级触发器首尾相接。
module delay_ff (
    input  logic       clk,
    input  logic [7:0] d,
    output logic [7:0] q
);
    logic [511:0] s;
    always_ff @(posedge clk) s <= {s[503:0], d};
    assign q = s[511:504];
endmodule
