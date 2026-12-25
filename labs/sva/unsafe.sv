// 工具没有报错，不等于工具算对了。
// 规矩：请求之后 1 – 3 个周期内来了应答，应答那一刻 good 必须为 1。
// 波形是写死的：三次请求，应答分别晚 1、2、3 个周期，good 一直是 0，所以每种写法都该报错 3 次。
`timescale 1ns/1ps
module unsafe;
    //                                       0123 4567 89ab cdef
    localparam logic [0:15] REQ = 16'b0100_0001_0000_0100;
    localparam logic [0:15] ACK = 16'b0010_0000_0100_0000;      // 第三次的应答在第 16 个周期
    logic clk = 1'b0, req, ack, good = 1'b0;
    int   cyc = 0;
    int   n_range [1:3] = '{0, 0, 0}, n_fixed [1:3] = '{0, 0, 0}, n_reg [1:3] = '{0, 0, 0};

    always #5 clk = ~clk;
    always @(posedge clk) cyc <= cyc + 1;
    assign req = cyc < 16 && REQ[cyc[3:0]];
    assign ack = cyc == 16 || (cyc < 16 && ACK[cyc[3:0]]);

    int late;                                                   // 这一次应答晚了几个周期
    always_comb late = cyc < 5 ? 1 : cyc < 12 ? 2 : 3;

    // 写法一：范围放在前件里
    p_range: assert property (@(posedge clk) req ##[1:3] ack |-> good)
        else n_range[$sampled(late)]++;

    // 写法二：拆成三条，每条的前件长度固定
    for (genvar k = 1; k <= 3; k++) begin : g_fixed
        p_fixed: assert property (@(posedge clk) req ##k ack |-> good) else n_fixed[k]++;
    end

    // 写法三：自己用寄存器记住“最近 3 个周期里有没有请求”
    logic [2:0] asked = 3'b000;
    always @(posedge clk) begin
        if (ack && asked != 3'b000) r_reg: assert (good) else n_reg[late]++;
        asked <= {asked[1:0], req};
    end

    initial begin
        #198;
        $display("                    晚 1 个周期   晚 2 个   晚 3 个   （都应当是 1）");
        $display("  范围放在前件里   %8d %11d %9d", n_range[1], n_range[2], n_range[3]);
        $display("  拆成三条定长的   %8d %11d %9d", n_fixed[1], n_fixed[2], n_fixed[3]);
        $display("  寄存器加立即断言 %8d %11d %9d", n_reg[1], n_reg[2], n_reg[3]);
        $finish;
    end
endmodule
