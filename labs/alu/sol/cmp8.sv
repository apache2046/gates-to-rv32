// 处理器的分支比较器，8 位版。六种条件都从同一次减法里读出来
//   cond 的编码和 RISC-V 分支指令里的一样：最低位的意思是“把答案反过来”
module cmp8 (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic [2:0] cond,
    output logic       take
);
    logic [7:0] diff;
    logic       carry;
    assign {carry, diff} = {1'b0, a} + {1'b0, ~b} + 9'd1;

    logic eq, ltu, lt;
    assign eq  = (diff == 8'd0);
    assign ltu = ~carry;
    assign lt  = (a[7] == b[7]) ? diff[7] : a[7];

    always_comb begin
        case (cond[2:1])
            2'b00:   take = eq  ^ cond[0];
            2'b10:   take = lt  ^ cond[0];
            2'b11:   take = ltu ^ cond[0];
            default: take = 1'b0;
        endcase
    end
endmodule
