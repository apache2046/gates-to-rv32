// 给工具的寄存器堆，和 rtl/regfile.sv 只差最后那个开门信号。
// 用锁存器搭：端口和 cpu/common/regfile.sv 一样，只供 BYPASS = 1 的流水线用。
//
// 写数据来自 WB 段的触发器，整个周期都不动。时钟的后半拍（clk 为低）让被写的那个字透明，拍末关上。
// 于是同一个周期里，读口在后半拍就看得见新值，也就是“先写后读”：旁路用的比较器和选择器一个也不用。
//
//   clk      ‾‾‾‾‾\_____/‾‾‾‾‾     we、waddr、wdata 在拍首变，这时 clk 为高，下面的或非门把它们挡住
//   gate[w]  ______/‾‾‾‾\______     只有被写的字透明半拍；关门在前，写数据下一次变化在后
//
// 使能在 clk 变低以前早已稳定，所以一个或非门就够了，用不着带锁存器的门控单元。
/* verilator lint_off UNUSEDPARAM */
module regfile #(
    parameter bit BYPASS = 1'b1                         // 只为了和原来的端口一致
) (
/* verilator lint_on UNUSEDPARAM */
    input  logic        clk,
    input  logic        we,
    input  logic [4:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [4:0]  raddr1,
    output logic [31:0] rdata1,
    input  logic [4:0]  raddr2,
    output logic [31:0] rdata2
);
`ifdef NO_GATE
    // 形式验证用的写法：触发器加旁路，每个周期从外面看都和锁存器版一样（另有证明）
    logic [31:0] regs [32];
    always_ff @(posedge clk) if (we) regs[waddr] <= wdata;
    assign rdata1 = (raddr1 == 5'd0) ? 32'd0 : (we && raddr1 == waddr) ? wdata : regs[raddr1];
    assign rdata2 = (raddr2 == 5'd0) ? 32'd0 : (we && raddr2 == waddr) ? wdata : regs[raddr2];
`else
    logic [31:0] rd1 [32], rd2 [32];                    // 每个字送给两个读口的那一份：没被选中就是 0
    assign rd1[0] = 32'd0;                              // x0 不占存储，读它时谁也没有被选中，自然是 0
    assign rd2[0] = 32'd0;

`ifndef SYNTHESIS
    /* verilator lint_off UNUSEDSIGNAL */
    logic [31:0] regs [32];
    /* verilator lint_on UNUSEDSIGNAL */
    assign regs[0] = 32'd0;
`endif

    for (genvar w = 1; w < 32; w++) begin : g_word
        logic        gate_n, gate;
        logic [31:0] q;
        assign gate_n = !(we && waddr == 5'(w));
        latch_gate u_gate (.clk (clk), .en_n (gate_n), .gate (gate));
        always_latch if (gate) q = wdata;
`ifndef SYNTHESIS
        assign regs[w] = q;                             // 测试台停机时照这个名字核对寄存器
`endif
        assign rd1[w] = q & {32{raddr1 == 5'(w)}};
        assign rd2[w] = q & {32{raddr2 == 5'(w)}};
    end

    always_comb begin
        rdata1 = 32'd0;
        rdata2 = 32'd0;
        for (int i = 0; i < 32; i++) begin
            rdata1 = rdata1 | rd1[i];
            rdata2 = rdata2 | rd2[i];
        end
    end
`endif
endmodule

// 锁存器的开门信号：clk 为低，并且轮到这个字。
// 时钟上的单元工具不会替你换大小，一个最小号的门带 32 个锁存器，边沿要 7 ns；换成 nor2_4 还要 3.9 ns，
// 因为工具把锁存器摆得很散，线比锁存器重。所以综合时点名一个小的或非门，后面跟一个大的时钟缓冲器。
// 点名还有一个好处：这一级不会被拆开重拼，长不出毛刺。
module latch_gate (
    input  logic clk,
    input  logic en_n,
    output logic gate
);
`ifdef SYNTHESIS
    logic g;
    sky130_fd_sc_hd__nor2_2   u_gate (.A (clk), .B (en_n), .Y (g));
    sky130_fd_sc_hd__clkbuf_8 u_buf  (.A (g), .X (gate));
`else
    assign gate = !(clk | en_n);
`endif
endmodule
