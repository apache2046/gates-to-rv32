// 检查：regfile
// 放进去的错误：写 x20 的时候，x21 的锁存器也开了门。
// 寄存器堆，用锁存器搭：端口和 cpu/common/regfile.sv 一样，只供 BYPASS = 1 的流水线用。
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
        assign gate_n = !(we && waddr == 5'(w == 21 ? 20 : w));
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

// 锁存器的开门信号：clk 为低，并且轮到这个字
module latch_gate (
    input  logic clk,
    input  logic en_n,
    output logic gate
);
    assign gate = !(clk | en_n);
endmodule
