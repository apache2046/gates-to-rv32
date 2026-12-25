// 两条 assign 驱动同一根线
module drive_bad (
    input  logic       sel,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = sel ? 8'h00 : a;
    assign y = sel ? b : 8'h00;
endmodule
