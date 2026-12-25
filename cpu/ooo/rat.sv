// 重命名表：每个寄存器最新的值，要到哪里去找。
//   busy = 0   在寄存器堆里
//   busy = 1   由 ROB 的第 id 项来给，算没算出来要去问那一项
module rat (
    input  logic            clk,
    input  logic            rst,           // 复位，也用来全部作废：ROB 清空了，最新的值就都在寄存器堆里
    // 派遣：这条指令要写 rd，从现在起，找 rd 的都去问它
    input  logic [1:0]      set,
    input  logic [1:0][4:0] set_rd,
    input  logic [1:0][5:0] set_id,
    // 提交：它的值写进了寄存器堆
    input  logic [1:0]      clr,
    input  logic [1:0][4:0] clr_rd,
    input  logic [1:0][5:0] clr_id,
    // 查四个源操作数
    input  logic [3:0][4:0] rs,
    output logic [3:0]      busy,
    output logic [3:0][5:0] id
);
    logic [31:0]      waiting;
    logic [31:0][5:0] map;

    always_ff @(posedge clk) begin
        if (rst) begin
            waiting <= '0;
        end else begin
            // 只有表里记的还是它，才能改回“在寄存器堆里”：后来又有人要写同一个寄存器，最新的就不是它了
            for (int k = 0; k < 2; k++)
                if (clr[k] && map[clr_rd[k]] == clr_id[k]) waiting[clr_rd[k]] <= 1'b0;
            for (int k = 0; k < 2; k++)
                if (set[k]) waiting[set_rd[k]] <= 1'b1;
        end
    end
    always_ff @(posedge clk) begin
        for (int k = 0; k < 2; k++)
            if (set[k]) map[set_rd[k]] <= set_id[k];             // 同一对里都写 rd，后写的盖住先写的
    end

    always_comb begin
        for (int i = 0; i < 4; i++) begin
            busy[i] = waiting[rs[i]];
            id[i]   = map[rs[i]];
        end
    end
endmodule
