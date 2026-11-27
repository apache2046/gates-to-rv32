// 练习 6.2（挑战）：串口接收器，8N1。收到一个完整的字节后，valid 为 1 并保持一拍，data 是收到的字节。
//
// 思路：
//   IDLE   等 rx 变成 0（起始位开始）
//   START  数半个位的时间，确认 rx 仍然是 0：这就站到了起始位的正中间
//   DATA   之后每数满一个位的时间采一次 rx，正好落在每个数据位的中间；低位先到
//   STOP   再数一个位的时间，rx 应当是 1；给出 valid
//
// rx 来自外部，和本地时钟没有关系，所以先用两级触发器“同步”一下再使用（已写好）。
module uart_rx #(
    parameter int CLKS_PER_BIT = 16
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       rx,
    output logic       valid,
    output logic [7:0] data
);
    localparam int CW = $clog2(CLKS_PER_BIT);

    typedef enum logic [1:0] {IDLE, START, DATA, STOP} state_t;

    state_t        state;
    logic [CW-1:0] clk_cnt;
    logic [2:0]    bit_idx;
    logic          rx_meta, rx_s;          // 两级同步器

    always_ff @(posedge clk) begin
        rx_meta <= rx;
        rx_s    <= rx_meta;
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            clk_cnt <= '0;
            bit_idx <= 3'd0;
            valid   <= 1'b0;
            data    <= 8'd0;
        end else begin
            valid <= 1'b0;
            // TODO：按上面的思路写出四个状态
            if (rx_s == 1'b0) state <= IDLE;
        end
    end
endmodule
