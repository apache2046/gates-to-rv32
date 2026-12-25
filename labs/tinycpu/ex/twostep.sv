// 练习 twostep：存储器换成同步读的，每条指令走两个周期，全部计算只用一个加法器。
//   FETCH 周期：addr 上是 pc。时钟沿过去，存储器才把第 pc 条送到 insn 上。
//               加法器这时没有事做，正好用它算 pc + 1，存回 pc
//   EXEC  周期：insn 到了，执行它：写寄存器、送出；jne 成立就把 pc 改成 target
module twostep (
    input  logic       clk,
    input  logic       rst,
    output logic [3:0] addr,        // 送给存储器的地址
    input  logic [7:0] insn,        // 上一个时钟沿的 addr 指着的那一条
    output logic       out_valid,   // 只在执行完 out 之后的那个周期为 1
    output logic [7:0] out_data
);
    typedef enum logic {FETCH, EXEC} state_t;
    state_t     state;
    logic [3:0] pc;
    assign addr = pc;

    // 拆开、译码：和 tinycpu 一样，不用改
    logic [1:0] op, rd, ra, rb;
    logic [3:0] imm, target;
    assign op     = insn[7:6];
    assign rd     = insn[5:4];
    assign ra     = insn[3:2];
    assign rb     = insn[1:0];
    assign imm    = insn[3:0];
    assign target = insn[5:2];
    logic is_set, is_add, is_out, is_jne;
    assign is_set = (op == 2'b00);
    assign is_add = (op == 2'b01);
    assign is_out = (op == 2'b10);
    assign is_jne = (op == 2'b11);

    logic [7:0] r [4];
    logic [7:0] a, b;
    assign a = r[ra];
    assign b = r[rb];

    // 唯一的加法器：现在只会算 a + b
    logic [7:0] x, y, sum;
    assign x   = a;
    assign y   = b;
    assign sum = x + y;

    // 写不写，写什么：现在 insn 还没有到的时候也在写
    logic       we, taken;
    logic [7:0] wdata;
    assign we    = is_set || is_add;
    assign wdata = is_set ? {4'd0, imm} : sum;
    assign taken = is_jne && (b != r[0]);
    always_ff @(posedge clk) begin
        if (we && !rst) r[rd] <= wdata;
    end

    // 状态、PC、输出口：把两个状态各做什么补上
    always_ff @(posedge clk) begin
        if (rst) begin
            state     <= FETCH;
            pc        <= 4'd0;
            out_valid <= 1'b0;
        end else begin
            state     <= FETCH;
            if (taken) pc <= target;
            out_valid <= is_out;
        end
        if (is_out) out_data <= b;
    end
endmodule
