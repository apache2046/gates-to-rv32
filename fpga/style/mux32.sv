// 32 选 1，每路 8 位。
module mux32 (
    input  logic [255:0] d,
    input  logic [4:0]   sel,
    output logic [7:0]   y
);
    assign y = d[8*sel +: 8];
endmodule
