// 分支比较器，照 cpu/trap/core_trap.sv 里 EX 段的写法：六种条件选一种
module branch (
    input  logic [31:0] a, b,
    input  logic [2:0]  f3,
    output logic        cond
);
    logic eq, lt, ltu;
    assign eq  = (a == b);
    assign lt  = ($signed(a) < $signed(b));
    assign ltu = (a < b);
    always_comb begin
        case (f3)
            3'b000:  cond = eq;          // beq
            3'b001:  cond = !eq;         // bne
            3'b100:  cond = lt;          // blt
            3'b101:  cond = !lt;         // bge
            3'b110:  cond = ltu;         // bltu
            default: cond = !ltu;        // bgeu
        endcase
    end
endmodule
