// 与非门，分两步写：先算出中间值 t，再用它
module nand2 (
    input  logic a,
    input  logic b,
    output logic y
);
    logic t;
    always_comb begin
        t = a & b;
        y = ~t;
    end
endmodule
