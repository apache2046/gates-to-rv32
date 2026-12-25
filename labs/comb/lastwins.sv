// 同一个 y 在块里被赋值三次：最后生效的是哪一次？
module lastwins (
    input  logic a,
    input  logic b,
    input  logic c,
    input  logic sel,
    output logic y
);
    always_comb begin
        y = a;
        y = b;
        if (sel) y = c;
    end
endmodule
