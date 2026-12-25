// 参考答案：最小的 I2C 主机。向一个 7 位地址的从设备写一个字节：
//   起始 → 7 位地址 + 0（写） → 应答 → 8 位数据 → 应答 → 停止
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
    assign slot_done = q_done && (phase == 2'd3);       // 这一位的四段都走完了
    assign mid       = q_done && (phase == 2'd1);       // SCL 高电平的正中间：对方的数据最稳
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
                    state   <= ADDR;
                end
                ADDR, DATA: if (slot_done) begin
                    shreg   <= {shreg[6:0], 1'b0};
                    bit_idx <= bit_idx + 3'd1;          // 8 位发完正好回到 0
                    if (bit_idx == 3'd7) begin
                        if (state == ADDR) state <= ACK1;
                        else               state <= ACK2;
                    end
                end
                ACK1: begin
                    if (mid && sda) nack <= 1'b1;       // 没有人把 SDA 拉低：没有应答
                    if (slot_done) begin
                        shreg <= hold;
                        if (nack) state <= STOP;
                        else      state <= DATA;
                    end
                end
                ACK2: begin
                    if (mid && sda) nack <= 1'b1;
                    if (slot_done) state <= STOP;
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
                ADDR, DATA: begin                       // SDA 只在 SCL 低的时候换
                    scl_low <= (phase == 2'd0) || (phase == 2'd3);
                    sda_low <= !shreg[7];
                end
                ACK1, ACK2: begin                       // 松开 SDA，听对方的
                    scl_low <= (phase == 2'd0) || (phase == 2'd3);
                    sda_low <= 1'b0;
                end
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
endmodule
