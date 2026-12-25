// APB 的规矩，写成电路（依据 AMBA APB 规范 IHI 0024E 第 3、4 章）。每条规矩一根线，被违反的那个周期为 1。
//   [0] psel 同时选中了两个外设
//   [1] penable = 1 却没有 psel，或者跳过了 SETUP 阶段
//   [2] SETUP 只能有一个周期，下一个周期必须进入 ACCESS
//   [3] 传输还没完成，psel、地址、方向、写数据变了，或者 penable 撤了
//   [4] 读的时候 pstrb 不是 0
module apb_rules #(
    parameter int NP = 1
) (
    input  logic          clk,
    input  logic          rst,
    input  logic [NP-1:0] psel,
    input  logic          penable,
    input  logic          pwrite,
    input  logic [31:0]   paddr,
    input  logic [31:0]   pwdata,
    input  logic [3:0]    pstrb,
    input  logic [NP-1:0] pready,
    output logic [4:0]    bad
);
    logic            sel, ready;
    logic            was_setup, was_wait;            // 上个周期是 SETUP；上个周期是 ACCESS，而且外设还没好
    logic [NP+68:0]  now, was;
    assign sel   = (psel != '0);
    assign ready = ((psel & pready) != '0);
    assign now   = {psel, pwrite, paddr, pwrite ? pwdata : 32'd0, pstrb};

    always_ff @(posedge clk) begin
        was_setup <= !rst && sel && !penable;
        was_wait  <= !rst && sel && penable && !ready;
        was       <= now;
    end

    assign bad[0] = (psel & (psel - 1'b1)) != '0;
    assign bad[1] = penable && (!sel || !(was_setup || was_wait));
    assign bad[2] = was_setup && !(sel && penable);
    assign bad[3] = (was_setup || was_wait) && (now != was || !penable);
    assign bad[4] = sel && !pwrite && pstrb != 4'd0;
endmodule
