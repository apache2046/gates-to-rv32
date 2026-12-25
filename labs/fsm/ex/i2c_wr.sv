// 练习：最小的 I2C 主机。向一个 7 位地址的从设备写一个字节：
//   起始 → 7 位地址 + 0（写） → 应答 → 8 位数据 → 应答 → 停止
// 地址那次没有等到应答，就跳过数据，直接停止。两次应答只要有一次没等到，done 的那个周期 nack 就是 1。
//
// 时间已经切好了：每一位占四段，phase 依次是 0（SCL 低）、1（高）、2（高）、3（低），由下面的计数器推进。
//   slot_done  这一位的最后一个时钟周期，状态只在这时候换
//   mid        SCL 高电平的正中间，读应答就在这时候读 sda
// 要补的有两处，都标了“补”：状态转移，和 ADDR / DATA / ACK1 / ACK2 时两根线怎么拉。
module i2c_wr #(
    parameter int QUARTER = 4               // SCL 一个周期分成四段，每段几个时钟周期；不小于 2
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       start,               // 高一个周期：收下 addr 和 data，开始传输
    input  logic [6:0] addr,
    input  logic [7:0] data,
    output logic       busy,
    output logic       done,                // 高一个周期：传输结束
    output logic       nack,                // done 时有效：1 表示有一次没有等到应答
    output logic       scl_low,             // 1：把 SCL 拉低；0：松手，由上拉电阻拉高
    output logic       sda_low,             // SDA 同样只有“拉低”和“松手”
    input  logic       sda                  // SDA 线此刻的电平：从设备也会拉低它
);
    localparam int QW = $clog2(QUARTER);

    typedef enum logic [2:0] {IDLE, START, ADDR, ACK1, DATA, ACK2, STOP} state_t;

    state_t        state;
    logic [QW-1:0] q_cnt;                   // 在一段之内数时钟
    logic [1:0]    phase;                   // 一位分成四段：0 低、1 高、2 高、3 低
    logic [2:0]    bit_idx;
    logic [7:0]    shreg;                   // I2C 是高位先发，所以往左移，看最高位
    logic [7:0]    hold;                    // 发地址的时候，数据先在这里等着
    logic          q_done, slot_done, mid;

    assign q_done    = (q_cnt == QW'(QUARTER - 1));
    assign slot_done = q_done && (phase == 2'd3);
    assign mid       = q_done && (phase == 2'd1);
    assign busy      = (state != IDLE);

    always_ff @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state   <= IDLE;
            q_cnt   <= '0;
            phase   <= 2'd0;
            bit_idx <= 3'd0;
            shreg   <= 8'd0;
            hold    <= 8'd0;
            nack    <= 1'b0;
        end else begin
            if (state == IDLE) begin
                q_cnt <= '0;
                phase <= 2'd0;
            end else begin
                q_cnt <= q_done ? '0 : q_cnt + 1'b1;
                if (q_done) phase <= phase + 2'd1;
            end

            case (state)
                IDLE: if (start) begin
                    shreg <= {addr, 1'b0};              // 最低位 0 表示“写”
                    hold  <= data;
                    nack  <= 1'b0;
                    state <= START;
                end
                START: if (slot_done) begin
                    bit_idx <= 3'd0;
                    state   <= STOP;                    // 补：这里应当去 ADDR；再补上 ADDR、ACK1、DATA、ACK2
                end
                STOP: if (slot_done) begin
                    done  <= 1'b1;
                    state <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end

    // 两根线都从触发器送出去：SCL 上多一个毛刺，从设备就会多数一位
    always_ff @(posedge clk) begin
        if (rst) begin
            scl_low <= 1'b0;
            sda_low <= 1'b0;
        end else begin
            case (state)
                START: begin                            // SCL 高的时候，SDA 从高到低
                    scl_low <= (phase == 2'd3);
                    sda_low <= (phase != 2'd0);
                end
                // 补：ADDR、DATA 和 ACK1、ACK2
                STOP: begin                             // SCL 高的时候，SDA 从低到高
                    scl_low <= (phase == 2'd0);
                    sda_low <= (phase == 2'd0) || (phase == 2'd1);
                end
                default: begin
                    scl_low <= 1'b0;
                    sda_low <= 1'b0;
                end
            endcase
        end
    end

    logic unused;
    assign unused = &{1'b0, mid, sda, shreg, hold, bit_idx};    // 都用上之后把这两行删掉
endmodule
