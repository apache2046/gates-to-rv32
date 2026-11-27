// 有意要的锁存器：en 为 1 时 q 跟着 d，en 为 0 时保持。
// always_latch 把这个意图写明，工具就不会把它当成“漏了分支”。
module dlatch (
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_latch begin
        if (en) q = d;
    end
endmodule
