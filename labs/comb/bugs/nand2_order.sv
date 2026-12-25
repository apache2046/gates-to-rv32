// 与非门，分两步写
module nand2 (
    input  logic a,
    input  logic b,
    output logic y
);
    logic t;
    always_comb begin
        y = ~t;
        t = a & b;
    end
endmodule
