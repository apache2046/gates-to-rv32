// always_comb：我说这是组合逻辑。en 为 0 时 q 是多少？没有说
module comb (input logic en, input logic [7:0] d, output logic [7:0] q);
    always_comb
        if (en) q = d;
endmodule
