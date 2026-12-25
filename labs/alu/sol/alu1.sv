// 八种带加减的运算，共用一个加法器：先选好两个操作数，再加一次，最后解释结果
module alu1 (
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [2:0]  op,
    output logic [31:0] y
);
    // ── 加法器前面：谁减谁 ──
    logic        add, swap, lone;
    logic [31:0] x, z, z_eff, add_y;
    logic [32:0] sum;
    assign add   = (op == 3'b000);
    assign swap  = (op == 3'b010) || (op == 3'b011);        // b - a，以及绝对值要用的 0 - a
    assign lone  = (op == 3'b011);
    assign x     = lone ? 32'd0 : swap ? b : a;
    assign z     = swap ? a : b;

    // ── 唯一的加法器 ──
    assign z_eff = add ? z : ~z;
    assign sum   = {1'b0, x} + {1'b0, z_eff} + {32'b0, !add};
    assign add_y = sum[31:0];

    // ── 加法器后面：结果怎么读 ──
    logic lt, ltu;
    assign ltu = ~sum[32];
    assign lt  = (a[31] == b[31]) ? sum[31] : a[31];

    always_comb begin
        case (op)
            3'b011:  y = ($signed(a) < 0) ? add_y : a;
            3'b100:  y = {31'b0, lt};
            3'b101:  y = {31'b0, ltu};
            3'b110:  y = lt ? a : b;
            3'b111:  y = lt ? b : a;
            default: y = add_y;
        endcase
    end
endmodule
