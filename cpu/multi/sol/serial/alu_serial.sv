// 位串行 ALU：每个周期算出结果的一位，从最低位开始，32 个周期算完。
// 和存储器一样握手：valid 拉高以后 a、b、op 保持不变，直到 ready 为 1 的那个周期，y 有效
module alu_serial (
    input  logic             clk,
    input  logic             rst,
    input  logic             valid,
    output logic             ready,
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    logic [4:0]  n;                          // 这个周期算第 n 位
    logic [31:0] q;                          // 已经算好的各位，从左边推进来
    logic        bit_y;                      // 结果的第 n 位
    assign ready = valid && (n == 5'd31);
    always_ff @(posedge clk) begin
        if (rst || !valid) n <= 5'd0;
        else               n <= n + 5'd1;    // 算完第 31 位，正好回到 0
        q <= {bit_y, q[31:1]};
    end

    // 移位：结果的第 n 位来自 a 的第 n ± shamt 位。算出来的编号出了 0 – 31 的界，最高位就是 1，
    // 这时补 0，算术右移补符号位。别的运算取 a[n]
    logic       right, bit_a;
    logic [5:0] from;
    assign right = (op == alu_pkg::ALU_SRL) || (op == alu_pkg::ALU_SRA);
    assign from  = right                    ? {1'b0, n} + {1'b0, b[4:0]} :
                   (op == alu_pkg::ALU_SLL) ? {1'b0, n} - {1'b0, b[4:0]} : {1'b0, n};
    assign bit_a = from[5] ? (op == alu_pkg::ALU_SRA) && a[31] : a[from[4:0]];

    // 加、减、比较：一个全加器，进位存在触发器里，留给下一位
    logic sub, carry, cin, sum, cout, lt;
    assign sub = (op == alu_pkg::ALU_SUB) || (op == alu_pkg::ALU_SLT) ||
                 (op == alu_pkg::ALU_SLTU);
    assign cin = (n == 5'd0) ? sub : carry;
    assign {cout, sum} = {1'b0, bit_a} + {1'b0, b[n] ^ sub} + {1'b0, cin};
    always_ff @(posedge clk) carry <= cout;
    // 只在最后一位有意义：无符号看有没有进位；有符号看差的符号，异号时看 a 的符号
    assign lt  = (op == alu_pkg::ALU_SLTU) ? !cout : (a[31] != b[31]) ? a[31] : sum;

    always_comb begin
        case (op)
            alu_pkg::ALU_XOR: bit_y = bit_a ^ b[n];
            alu_pkg::ALU_OR:  bit_y = bit_a | b[n];
            alu_pkg::ALU_AND: bit_y = bit_a & b[n];
            alu_pkg::ALU_SLL, alu_pkg::ALU_SRL, alu_pkg::ALU_SRA: bit_y = bit_a;
            default:          bit_y = sum;
        endcase
    end

    assign y = (op == alu_pkg::ALU_SLT || op == alu_pkg::ALU_SLTU) ? {31'b0, lt}
                                                                   : {bit_y, q[31:1]};
endmodule
