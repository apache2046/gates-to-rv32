// GPIO：32 根输出、32 根输入，输入的跳变可以引发中断。最简单的外设，想加新外设就从它抄起。
//   0x00  OUT      输出引脚，可读可写
//   0x04  IN       输入引脚现在的样子（过了两级同步器，晚两个周期），只读
//   0x08  IE_RISE  为 1 的位：从 0 变 1 时记一次中断
//   0x0c  IE_FALL  为 1 的位：从 1 变 0 时记一次中断
//   0x10  IP       记下的跳变；写 1 清掉对应的位。只要有一位是 1，中断线就举着
// 寄存器都是 32 位的，用 lw / sw 访问；窄的写不起作用。
module gpio (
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
    // 引脚与中断
    input  logic [31:0] pins_in,
    output logic [31:0] pins_out,
    output logic        irq
);
    logic wr;
    assign pready  = 1'b1;                                               // 从不要求等待
    assign pslverr = 1'b0;                                               // 从不拒绝
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);       // 真正写进来的那个周期

    // ── 输入：两级同步器，再留一份上个周期的样子，用来找跳变 ──
    logic [31:0] meta, now, was, rise, fall;
    always_ff @(posedge clk) {was, now, meta} <= {now, meta, pins_in};
    assign rise = now & ~was;
    assign fall = ~now & was;

    logic [31:0] ie_rise, ie_fall, ip, clear;
    assign clear = (wr && paddr[11:2] == 10'd4) ? pwdata : 32'd0;
    always_ff @(posedge clk) begin
        if (rst) begin
            pins_out <= 32'd0;
            ie_rise  <= 32'd0;
            ie_fall  <= 32'd0;
            ip       <= 32'd0;
        end else begin
            if (wr)
                case (paddr[11:2])
                    10'd0: pins_out <= pwdata;
                    10'd2: ie_rise  <= pwdata;
                    10'd3: ie_fall  <= pwdata;
                    default: ;
                endcase
            if (wr && paddr[11:2] == 10'd4) ip <= pwdata;
            else                            ip <= ip | (rise & ie_rise) | (fall & ie_fall);
        end
    end
    assign irq = (ip != 32'd0);

    always_comb begin
        case (paddr[11:2])
            10'd0:   prdata = pins_out;
            10'd1:   prdata = now;
            10'd2:   prdata = ie_rise;
            10'd3:   prdata = ie_fall;
            10'd4:   prdata = ip;
            default: prdata = 32'd0;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:12], paddr[1:0]};
endmodule
