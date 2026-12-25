// CLINT：每颗核自己的两个中断。软件中断是一个可以写的位，定时器中断是一个比较器。
//   0x0000  msip      第 0 位：1 = 请求软件中断
//   0x4000  mtimecmp  64 位，低字在前：mtime 走到这个数，就请求定时器中断
//   0xbff8  mtime     64 位，低字在前：一直往上数，每 TICK 个时钟周期加 1；可以写
// 寄存器都是 32 位的，用 lw / sw 访问；窄的写不起作用。
module clint #(
    parameter int TICK = 1
) (
    input  logic        clk,
    input  logic        rst,
    // APB
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr,
    // 给处理器
    output logic [63:0] mtime,
    output logic        irq_software,
    output logic        irq_timer
);
    logic [63:0] mtimecmp;
    logic        wr;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);

    // ── 每 TICK 个周期一个节拍 ──
    logic step;
    if (TICK <= 1) begin : g_every
        assign step = 1'b1;
    end else begin : g_div
        logic [$clog2(TICK)-1:0] cnt;
        assign step = (cnt == ($clog2(TICK))'(TICK - 1));
        always_ff @(posedge clk) cnt <= (rst || step) ? '0 : cnt + 1'b1;
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            irq_software <= 1'b0;
            mtimecmp     <= '1;                    // 复位后不会有定时器中断
            mtime        <= 64'd0;
        end else begin
            if (step) mtime <= mtime + 64'd1;
            if (wr)
                case (paddr[15:2])
                    14'h0000: irq_software    <= pwdata[0];
                    14'h1000: mtimecmp[31:0]  <= pwdata;
                    14'h1001: mtimecmp[63:32] <= pwdata;
                    14'h2ffe: mtime[31:0]     <= pwdata;
                    14'h2fff: mtime[63:32]    <= pwdata;
                    default: ;
                endcase
        end
    end

    // 64 位的比较很长，结果寄存一级再送出去：改了 mtimecmp，中断线下个周期才跟着变
    always_ff @(posedge clk) irq_timer <= !rst && (mtime[31:0] >= mtimecmp[31:0]);

    always_comb begin
        case (paddr[15:2])
            14'h0000: prdata = {31'd0, irq_software};
            14'h1000: prdata = mtimecmp[31:0];
            14'h1001: prdata = mtimecmp[63:32];
            14'h2ffe: prdata = mtime[31:0];
            14'h2fff: prdata = mtime[63:32];
            default:  prdata = 32'd0;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:16], paddr[1:0]};
endmodule
