// 只会读的 AXI4 主设备：给它起始地址和字数，它拆成一串 burst 去读，按次序交出数据。DMA 的读半边就是这个样子。
//   MAXB  一次 burst 最多几拍           OUT  最多同时有几次 burst 在路上（outstanding）
module axi_reader #(
    parameter int MAXB = 16,
    parameter int OUT  = 4
) (
    input  logic        clk,
    input  logic        rst,
    // 命令
    input  logic        start,
    input  logic [31:0] addr,               // 按字对齐
    input  logic [15:0] words,              // 至少 1 个字
    output logic        busy,
    // 读地址
    output logic        arvalid,
    input  logic        arready,
    output logic [31:0] araddr,
    output logic [7:0]  arlen,
    output logic [2:0]  arsize,
    output logic [1:0]  arburst,
    // 读数据
    input  logic        rvalid,
    output logic        rready,
    input  logic [31:0] rdata,
    input  logic [1:0]  rresp,
    input  logic        rlast,
    // 交出去的数据
    output logic        valid,
    input  logic        ready,
    output logic [31:0] data,
    output logic        error               // 有一拍报过错
);
    logic [31:0] next;                      // 下一次 burst 的起始地址
    logic [15:0] to_ask, to_get;            // 还有几个字没有请求；还有几个字没有收到
    logic [7:0]  flying;                    // 有几次 burst 在路上

    // ── 这一次 burst 取几拍：剩下的字数、MAXB、离下一个 4 KB 边界还有几个字，三者取最小 ──
    logic [15:0] room, n;
    assign room = 16'd1024 - {6'd0, next[11:2]};
    always_comb begin
        n = to_ask;
        if (n > 16'(MAXB)) n = 16'(MAXB);
        if (n > room)      n = room;
    end

    assign arvalid = (to_ask != 16'd0) && (flying < 8'(OUT));
    assign araddr  = next;
    assign arlen   = 8'(n - 16'd1);
    assign arsize  = 3'b010;
    assign arburst = 2'b01;

    assign rready = ready;                  // 下游收得下，才从总线上收
    assign valid  = rvalid;
    assign data   = rdata;
    assign busy   = (to_get != 16'd0);

    logic ask, get, burst_done;
    assign ask        = arvalid && arready;
    assign get        = rvalid && rready;
    assign burst_done = get && rlast;

    always_ff @(posedge clk) begin
        if (rst) begin
            to_ask <= 16'd0;
            to_get <= 16'd0;
            flying <= 8'd0;
            next   <= 32'd0;
            error  <= 1'b0;
        end else if (start && !busy) begin
            to_ask <= words;
            to_get <= words;
            next   <= addr;
            error  <= 1'b0;
        end else begin
            if (ask) begin
                next   <= next + {14'd0, n, 2'b00};
                to_ask <= to_ask - n;
            end
            if (get) begin
                to_get <= to_get - 16'd1;
                error  <= error || rresp[1];
            end
            flying <= flying + 8'(ask) - 8'(burst_done);
        end
    end

    logic unused;
    assign unused = rresp[0];
endmodule
