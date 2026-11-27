// 错误的异步 FIFO：和 afifo.sv 只差一处，指针没有换成 Gray 码，二进制的各位直接过同步器。
// 普通的仿真里它完全正常。
module afifo #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 8,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             wclk,
    input  logic             wrst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    input  logic             rclk,
    input  logic             rrst,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data,
    output logic [AW:0]      out_count
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW:0]      wbin, rbin;
    logic [AW:0]      rbin_w;                       // 读指针，同步到 wclk 域
    logic [AW:0]      wbin_r;                       // 写指针，同步到 rclk 域
    logic             full, empty, push, pop;

    // ── 写入端（wclk 域）──
    assign in_ready = !full;
    assign push     = in_valid && in_ready;

    always_ff @(posedge wclk) begin
        if (wrst)      wbin <= '0;
        else if (push) wbin <= wbin + 1'b1;
    end

    always_ff @(posedge wclk) begin
        if (push) mem[wbin[AW-1:0]] <= in_data;
    end

    for (genvar i = 0; i <= AW; i++) begin : g_r2w
        sync2 u (.clk(wclk), .d(rbin[i]), .q(rbin_w[i]));      // 错在这里：二进制加 1 时可能好几位一起变
    end

    assign full = (wbin[AW-1:0] == rbin_w[AW-1:0]) && (wbin[AW] != rbin_w[AW]);

    // ── 读出端（rclk 域）──
    assign out_valid = !empty;
    assign pop       = out_valid && out_ready;

    always_ff @(posedge rclk) begin
        if (rrst)     rbin <= '0;
        else if (pop) rbin <= rbin + 1'b1;
    end

    for (genvar i = 0; i <= AW; i++) begin : g_w2r
        sync2 u (.clk(rclk), .d(wbin[i]), .q(wbin_r[i]));      // 同上
    end

    assign empty = (rbin == wbin_r);

    assign out_count = wbin_r - rbin;
    assign out_data  = mem[rbin[AW-1:0]];
endmodule
