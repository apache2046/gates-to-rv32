// 练习 syncn 的参考答案
module syncn #(
    parameter int STAGES = 2
) (
    input  logic clk,
    input  logic d,
    output logic q
);
    logic [STAGES-1:0] s;                   // s[0] 是第一级，s[STAGES-1] 是最后一级

    always_ff @(posedge clk) s <= {s[STAGES-2:0], d};

    assign q = s[STAGES-1];
endmodule
