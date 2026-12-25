// Zbb 的规范：给出一条指令和它读到的两个值，说出它“应该”往 rd 里写什么。写法照着 cpu/tb/rv_spec.sv：
// 按整条指令的位模式一行一行匹配。运算一律照手册的说法写，不照处理器里电路的样子写
module zbb_spec (
    input  logic [31:0] insn,
    input  logic [31:0] a,          // rs1 的值
    input  logic [31:0] b,          // rs2 的值
    output logic        hit,        // 是这 18 条里的一条
    output logic        uses_rs2,   // 要读 rs2
    output logic [31:0] value       // 应当写进 rd 的值
);
    // 要数的、要转的，先用循环一位一位地算好
    logic [31:0] lead, trail, ones, right, left;
    logic [4:0]  n;
    logic        less;                                          // 有符号的 a < b
    assign less = $signed(a) < $signed(b);
    assign n = insn[5] ? b[4:0] : insn[24:20];                  // rori 的移位量写在指令里
    always_comb begin
        lead  = 32'd0;
        trail = 32'd0;
        ones  = 32'd0;
        for (int i = 0; i < 32; i++) begin
            if ((a >> (31 - i)) == 32'd0) lead  = lead + 32'd1;     // 最高的 i + 1 位全是 0
            if ((a << (31 - i)) == 32'd0) trail = trail + 32'd1;    // 最低的 i + 1 位全是 0
            if (a[i])                     ones  = ones + 32'd1;
            right[i] = a[5'(i) + n];                                // 下标绕回来：循环移位的定义
            left[i]  = a[5'(i) - n];
        end
    end

    always_comb begin
        hit = 1'b1; uses_rs2 = 1'b1; value = 32'd0;
        casez (insn)                                            // 读 rs1 和 rs2 的九条
        32'b0100000_?????_?????_111_?????_0110011: value = a & ~b;                     // andn
        32'b0100000_?????_?????_110_?????_0110011: value = a | ~b;                     // orn
        32'b0100000_?????_?????_100_?????_0110011: value = ~(a ^ b);                   // xnor
        32'b0000101_?????_?????_100_?????_0110011: value = less ? a : b;               // min
        32'b0000101_?????_?????_101_?????_0110011: value = (a < b) ? a : b;            // minu
        32'b0000101_?????_?????_110_?????_0110011: value = less ? b : a;               // max
        32'b0000101_?????_?????_111_?????_0110011: value = (a < b) ? b : a;            // maxu
        32'b0110000_?????_?????_001_?????_0110011: value = left;                       // rol
        32'b0110000_?????_?????_101_?????_0110011: value = right;                      // ror
        default: begin                                          // 只读 rs1 的九条
            uses_rs2 = 1'b0;
            casez (insn)
            32'b0110000_?????_?????_101_?????_0010011: value = right;                  // rori
            32'b0110000_00000_?????_001_?????_0010011: value = lead;                   // clz
            32'b0110000_00001_?????_001_?????_0010011: value = trail;                  // ctz
            32'b0110000_00010_?????_001_?????_0010011: value = ones;                   // cpop
            32'b0110000_00100_?????_001_?????_0010011: value = {{24{a[7]}}, a[7:0]};   // sext.b
            32'b0110000_00101_?????_001_?????_0010011: value = {{16{a[15]}}, a[15:0]}; // sext.h
            32'b0000100_00000_?????_100_?????_0110011: value = {16'd0, a[15:0]};       // zext.h
            32'b0010100_00111_?????_101_?????_0010011:                                 // orc.b
                for (int k = 0; k < 4; k++)
                    value[8*k +: 8] = (a[8*k +: 8] == 8'd0) ? 8'h00 : 8'hFF;
            32'b0110100_11000_?????_101_?????_0010011:                                 // rev8
                for (int k = 0; k < 4; k++) value[8*k +: 8] = a[8*(3-k) +: 8];
            default: hit = 1'b0;
            endcase
        end
        endcase
    end
endmodule
