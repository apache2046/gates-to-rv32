// unique case：向工具承诺“任何时刻恰好有一个分支匹配”。
// grant 约定是独热码（三位里只有一位为 1）。
module uniq (
    input  logic [2:0] grant,
    output logic [1:0] idx
);
    always_comb begin
        idx = 2'd0;
        unique case (grant)
            3'b001: idx = 2'd0;
            3'b010: idx = 2'd1;
            3'b100: idx = 2'd2;
        endcase
    end
endmodule
