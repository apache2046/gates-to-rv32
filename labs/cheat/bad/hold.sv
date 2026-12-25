// en 为 0 时 q 是多少？代码没有说
module hold_bad (
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_comb begin
        if (en) q = d;
    end
endmodule
