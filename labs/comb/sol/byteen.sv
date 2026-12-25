// 字节使能：size 决定写几个字节，addr 决定从哪个字节开始；不对齐或 size 不合法时 bad 为 1、一个字节都不写
module byteen (
    input  logic [1:0] size,
    input  logic [1:0] addr,
    output logic [3:0] be,
    output logic       bad
);
    always_comb begin
        be  = 4'b0000;                              // 默认：不写，也没有错
        bad = 1'b0;
        case (size)
            2'd0:    be = 4'b0001 << addr;          // 1 个字节：哪里都行
            2'd1:
                if (addr[0]) bad = 1'b1;            // 2 个字节：只能从偶数位置开始
                else         be  = 4'b0011 << addr;
            2'd2:
                if (addr != 2'd0) bad = 1'b1;       // 4 个字节：只能从 0 开始
                else              be  = 4'b1111;
            default: bad = 1'b1;
        endcase
    end
endmodule
