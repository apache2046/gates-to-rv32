// 故意写错的版本 2：忘了用 sel，输出永远等于 a。
module mux2 (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic y
);
    assign y = a;
endmodule
