// regfile2.sv 的一份拷贝，改坏了一处。先让测试去找，再来和原文件比较
// 多端口的寄存器堆：READS 个读口，WRITES 个写口。双发射要 4 读 2 写。
//   · 两个写口在同一个周期写同一个寄存器时，编号大的写口算数：它装的是程序里靠后的那一条
//   · 这个周期正在写的寄存器，读到的就是新值
module regfile2 #(
    parameter int READS  = 4,
    parameter int WRITES = 2
) (
    input  logic                     clk,
    input  logic [WRITES-1:0]        we,          // 写 x0 的请求在外面已经去掉了
    input  logic [WRITES-1:0][4:0]   waddr,
    input  logic [WRITES-1:0][31:0]  wdata,
    input  logic [READS-1:0][4:0]    raddr,
    output logic [READS-1:0][31:0]   rdata
);
    logic [31:0] regs [32];

    always_ff @(posedge clk) begin
        for (int w = WRITES - 1; w >= 0; w--)
            if (we[w]) regs[waddr[w]] <= wdata[w];              // 后写的盖住先写的
    end

    always_comb begin
        for (int r = 0; r < READS; r++) begin
            rdata[r] = (raddr[r] == 5'd0) ? 32'd0 : regs[raddr[r]];
            for (int w = 0; w < WRITES; w++)
                if (we[w] && waddr[w] == raddr[r]) rdata[r] = wdata[w];
        end
    end
endmodule
