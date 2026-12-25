// forwarding 网络：OPS 个操作数，每个都要在 SRCS 个“算好了、还没写回”的结果里找自己要的那个。
// 单发射是 2 × 2，双发射是 4 × 4：宽度翻一倍，比较器变成四倍。把它单独写成一个模块，就能换几个宽度量一量
module fwdnet #(
    parameter int OPS  = 4,
    parameter int SRCS = 4
) (
    input  logic [OPS-1:0][4:0]   rs,          // 每个操作数要读哪个寄存器
    input  logic [OPS-1:0][31:0]  rf_data,     // 在 ID 段从寄存器堆读到的值
    input  logic [SRCS-1:0]       src_we,      // 各个来源，编号越小越新。气泡、不写寄存器的指令、写 x0 的，we 都是 0
    input  logic [SRCS-1:0][4:0]  src_rd,
    input  logic [SRCS-1:0][31:0] src_data,
    output logic [OPS-1:0][31:0]  data
);
    always_comb begin
        for (int k = 0; k < OPS; k++) begin
            data[k] = rf_data[k];
            for (int s = SRCS - 1; s >= 0; s--)                             // 从旧往新找，后赋的值盖住先赋的，
                if (src_we[s] && src_rd[s] == rs[k]) data[k] = src_data[s];    // 最后留下的就是最新的
        end
    end
endmodule
