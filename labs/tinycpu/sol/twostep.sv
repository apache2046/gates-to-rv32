// 每条指令走两个周期的 tinycpu：存储器是同步读的，全部计算只用一个加法器。
//   FETCH 周期：addr 上是 pc。时钟沿过去，存储器才把第 pc 条送到 insn 上；加法器算 pc + 1
//   EXEC  周期：insn 到了，执行它；加法器算 a + b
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

    // 拆开、译码：和 tinycpu 一样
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

    // 唯一的加法器：先选好两个加数，再加一次
    logic [7:0] x, y, sum;
    assign x   = (state == FETCH) ? {4'd0, pc} : a;
    assign y   = (state == FETCH) ? 8'd1       : b;
    assign sum = x + y;

    // 只有 EXEC 周期里的 insn 算数
    logic       we, taken;
    logic [7:0] wdata;
    assign we    = (state == EXEC) && (is_set || is_add);
    assign wdata = is_set ? {4'd0, imm} : sum;
    assign taken = is_jne && (b != r[0]);
    always_ff @(posedge clk) begin
        if (we && !rst) r[rd] <= wdata;
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state     <= FETCH;
            pc        <= 4'd0;
            out_valid <= 1'b0;
        end else if (state == FETCH) begin
            state     <= EXEC;
            pc        <= sum[3:0];
            out_valid <= 1'b0;
        end else begin
            state     <= FETCH;
            if (taken) pc <= target;
            out_valid <= is_out;
            if (is_out) out_data <= b;
        end
    end
endmodule
