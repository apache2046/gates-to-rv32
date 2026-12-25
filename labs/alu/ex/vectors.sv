// 练习 vectors：给 ALU 挑测试向量。最多 8 组，要让 bugs/ 里七份写错的 ALU 全都露馅
`timescale 1ns/1ps
module tb_vectors;
    import alu_pkg::*;

    logic [31:0] a, b, y;
    alu_op_t     op;
    int          used = 0, bad = 0;

    alu dut (.a(a), .b(b), .op(op), .y(y));

    // ──────────────── 只改这一段 ────────────────
    // try_one(运算, a, b)：标准答案由下面的参考模型算，不用你写
    task automatic all_vectors;
        try_one(ALU_ADD, 32'hFFFF_FFF0, 32'h0000_0003);
        try_one(ALU_OR,  32'hFFFF_FFF0, 32'h0000_0003);
        try_one(ALU_SRA, 32'h0000_1000, 32'h0000_0004);
        try_one(ALU_SLT, 32'h0000_0003, 32'h0000_0005);
    endtask
    // ────────────────────────────────────────────

    function automatic logic [31:0] model(input alu_op_t k,
                                          input logic [31:0] x, input logic [31:0] z);
        logic signed [63:0] sx, sz, ux, uz, r;
        sx = {{32{x[31]}}, x};
        sz = {{32{z[31]}}, z};
        ux = {32'b0, x};
        uz = {32'b0, z};
        r  = 64'sd0;
        case (k)
            ALU_ADD:  r = ux + uz;
            ALU_SUB:  r = ux - uz;
            ALU_SLT:  r = (sx - sz < 0) ? 64'sd1 : 64'sd0;
            ALU_SLTU: r = (ux - uz < 0) ? 64'sd1 : 64'sd0;
            ALU_SLL:  begin r = ux; repeat (z % 32) r = r * 2; end
            ALU_SRL:  begin r = ux; repeat (z % 32) r = {1'b0, r[63:1]}; end
            ALU_SRA:  begin r = sx; repeat (z % 32) r = {r[63], r[63:1]}; end
            ALU_XOR:  r = ux ^ uz;
            ALU_OR:   r = ux | uz;
            ALU_AND:  r = ux & uz;
            default:  r = 64'sd0;
        endcase
        model = r[31:0];
    endfunction

    task automatic try_one(input alu_op_t k, input logic [31:0] x, input logic [31:0] z);
        op = k; a = x; b = z;
        #1;
        used++;
        if (y !== model(k, x, z)) bad++;
    endtask

    initial begin
        all_vectors;
        $display("USED %0d BAD %0d", used, bad);        // 给裁判脚本看的
        $finish;
    end
endmodule
