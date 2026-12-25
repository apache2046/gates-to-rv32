// 先给默认值，每条路都赋到了
module hold (
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_comb begin
        q = '0;
        if (en) q = d;
    end
endmodule
