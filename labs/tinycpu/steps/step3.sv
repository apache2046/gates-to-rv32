// 第三步，加上 add：读两个寄存器，加起来，写回去
module tinycpu (
    input  logic       clk,
    input  logic       rst,
    output logic [3:0] pc,          // 程序计数器：现在执行第几条
    input  logic [7:0] insn,        // ROM 里的这一条
    output logic       out_valid,
    output logic [7:0] out_data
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
    assign op     = insn[7:6];
    assign rd     = insn[5:4];
    assign ra     = insn[3:2];
    assign rb     = insn[1:0];
    assign imm    = insn[3:0];

    // 译码：认出是哪一条
    logic is_set, is_add;
    assign is_set = (op == 2'b00);
    assign is_add = (op == 2'b01);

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

    // 输出口：第四步再做，先接成 0
    assign out_valid = 1'b0;
    assign out_data  = 8'd0;

    // 下一个 PC：下一条
    assign pc_next = pc + 4'd1;
endmodule
