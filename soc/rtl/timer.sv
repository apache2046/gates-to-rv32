// 定时器：mtime 每个时钟周期加 1；mtime >= mtimecmp 时一直请求中断，直到程序把 mtimecmp 改大。
// 四个 32 位的字：
//   +0  mtime    低 32 位        +4   mtime    高 32 位
//   +8  mtimecmp 低 32 位        +12  mtimecmp 高 32 位
module timer (
    input  logic        clk,
    input  logic        rst,
    input  logic        we,            // 本拍写一个字
    input  logic [1:0]  addr,          // 第几个字
    input  logic [31:0] wdata,
    output logic [31:0] rdata,
    output logic        irq
);
    logic [63:0] mtime, mtimecmp;

    always_ff @(posedge clk) begin
        if (rst) begin
            mtime    <= 64'd0;
            mtimecmp <= '1;                    // 复位后是最大值：永远追不上，也就不会请求中断
        end else begin
            mtime <= mtime + 64'd1;
            if (we) begin
                case (addr)
                    2'd0: mtime[31:0]     <= wdata;
                    2'd1: mtime[63:32]    <= wdata;
                    2'd2: mtimecmp[31:0]  <= wdata;
                    2'd3: mtimecmp[63:32] <= wdata;
                endcase
            end
        end
    end

    always_comb begin
        case (addr)
            2'd0: rdata = mtime[31:0];
            2'd1: rdata = mtime[63:32];
            2'd2: rdata = mtimecmp[31:0];
            2'd3: rdata = mtimecmp[63:32];
        endcase
    end

    assign irq = (mtime >= mtimecmp);
endmodule
