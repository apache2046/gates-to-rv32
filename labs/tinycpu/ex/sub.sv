// 练习 sub：给处理器加上第五条指令。现在这份是 tinycpu.sv 的原样，还不认识 sub
//   sub rd, rb      机器码 10 dd 01 bb      rd = rd - rb
// 对照数据通路图想清楚再动手：谁来认出它？减数和被减数从哪里来？结果从哪里进寄存器？
module tinycpu (
    input  logic       clk,
    input  logic       rst,
    output logic [3:0] pc,          // 程序计数器：现在执行第几条
    input  logic [7:0] insn,        // ROM 里的这一条
    output logic       out_valid,   // 刚刚执行完一条 out
    output logic [7:0] out_data     // 它送出的数，一直保持到下一条 out
);
    // PC：每个时钟沿换成“下一个 PC”
    logic [3:0] pc_next;
    always_ff @(posedge clk) begin
        if (rst) pc <= 4'd0;
        else     pc <= pc_next;
    end

    // 拆开指令：每一段接到哪里是固定的，用不用得上，看 op
    logic [1:0] op;
    logic [1:0] rd;                 // 写哪个寄存器
    logic [1:0] ra;                 // 读口 a 读哪个
    logic [1:0] rb;                 // 读口 b 读哪个
    logic [3:0] imm;                // set 的常数
    logic [3:0] target;             // jne 的目标
    assign op     = insn[7:6];
    assign rd     = insn[5:4];
    assign ra     = insn[3:2];
    assign rb     = insn[1:0];
    assign imm    = insn[3:0];
    assign target = insn[5:2];

    // 译码：认出是哪一条
    logic is_set, is_add, is_out, is_jne;
    assign is_set = (op == 2'b00);
    assign is_add = (op == 2'b01);
    assign is_out = (op == 2'b10);
    assign is_jne = (op == 2'b11);

    // 四个寄存器：两个读口随时在读，写口只在时钟沿写。复位期间不许写
    logic [7:0] r [4];
    logic [7:0] a, b;
    logic [7:0] wdata;
    logic       we;
    assign a = r[ra];
    assign b = r[rb];
    always_ff @(posedge clk) begin
        if (we && !rst) r[rd] <= wdata;
    end

    // 写不写，写什么
    assign we    = is_set || is_add;
    assign wdata = is_set ? {4'd0, imm} : a + b;

    // 输出口：out 送出 b
    always_ff @(posedge clk) begin
        if (rst) out_valid <= 1'b0;
        else     out_valid <= is_out;
        if (is_out) out_data <= b;
    end

    // 下一个 PC：平时是下一条；jne 比出来不相等，就去 target
    logic taken;
    assign taken   = is_jne && (b != r[0]);
    assign pc_next = taken ? target : pc + 4'd1;
endmodule
