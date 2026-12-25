// 灯控器，第一步的版本改成六路
module panel #(
    parameter int CLK_HZ  = 25_000_000,             // 时钟频率
    parameter int BAUD    = 115_200,                // 串口波特率
    parameter int TICK_HZ = 64                      // 每秒几个节拍
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       rx,
    output logic       tx,
    output logic [5:0] lamp
);
    localparam int CLKS_PER_BIT = CLK_HZ / BAUD;
    localparam int TICK_DIV     = CLK_HZ / TICK_HZ;

    typedef enum logic [1:0] {TAKE, HOLD, SEND_STATUS, SEND_DATA} state_t;

    logic        rx_valid, rx_ready, rx_frame_err, rx_overrun;
    logic [7:0]  rx_data;
    logic        in_valid, in_ready, cmd_valid, cmd_ready;
    logic [15:0] in_cmd, cmd;
    logic        tx_valid, tx_ready;
    logic [7:0]  tx_data;

    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_rx (
        .clk(clk), .rst(rst), .rx(rx), .valid(rx_valid), .ready(rx_ready), .data(rx_data),
        .frame_err(rx_frame_err), .overrun(rx_overrun));

    fifo #(.WIDTH(16), .DEPTH(8)) u_queue (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_data(in_cmd),
        .out_valid(cmd_valid), .out_ready(cmd_ready), .out_data(cmd));

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk(clk), .rst(rst), .valid(tx_valid), .ready(tx_ready), .data(tx_data), .tx(tx));

    // ── 两个字节拼成一条命令 ──
    logic       have_first;                         // 前一半已经到了
    logic [7:0] first;

    assign rx_ready = !have_first || in_ready;
    assign in_valid = have_first && rx_valid;
    assign in_cmd   = {first, rx_data};

    always_ff @(posedge clk) begin
        if (rst || rx_frame_err || rx_overrun) begin
            have_first <= 1'b0;
        end else if (rx_valid && rx_ready) begin
            have_first <= !have_first;
            if (!have_first) first <= rx_data;
        end
    end

    // ── 节拍：每 TICK_DIV 个周期一个，闪烁和 WAIT 按它计时 ──
    logic [$clog2(TICK_DIV)-1:0] tick_cnt;
    logic                        tick;

    assign tick = (tick_cnt == $clog2(TICK_DIV)'(TICK_DIV - 1));
    always_ff @(posedge clk) begin
        if (rst || tick) tick_cnt <= '0;
        else             tick_cnt <= tick_cnt + 1'b1;
    end

    // ── 执行命令 ──
    state_t           state;
    logic [7:0]       left;                         // 还要等几个节拍
    logic [7:0]       status, value;                // 回音的两个字节
    panel_pkg::mode_t mode0, mode1, mode2, mode3, mode4, mode5;
    logic [7:0]       level0, level1, level2, level3, level4, level5;
    logic [7:0]       rate0, rate1, rate2, rate3, rate4, rate5;

    assign cmd_ready = (state == TAKE);
    assign tx_valid  = (state == SEND_STATUS) || (state == SEND_DATA);
    assign tx_data   = (state == SEND_STATUS) ? status : value;

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= TAKE;
            left   <= 8'd0;
            status <= 8'd0;
            value  <= 8'd0;
            mode0  <= panel_pkg::LAMP_OFF;
            mode1  <= panel_pkg::LAMP_OFF;
            mode2  <= panel_pkg::LAMP_OFF;
            mode3  <= panel_pkg::LAMP_OFF;
            mode4  <= panel_pkg::LAMP_OFF;
            mode5  <= panel_pkg::LAMP_OFF;
            level0 <= 8'd0;
            level1 <= 8'd0;
            level2 <= 8'd0;
            level3 <= 8'd0;
            level4 <= 8'd0;
            level5 <= 8'd0;
            rate0  <= 8'd0;
            rate1  <= 8'd0;
            rate2  <= 8'd0;
            rate3  <= 8'd0;
            rate4  <= 8'd0;
            rate5  <= 8'd0;
        end else begin
            case (state)
                TAKE: if (cmd_valid) begin
                    state  <= SEND_STATUS;
                    status <= panel_pkg::ACK;
                    value  <= 8'd0;
                    case (cmd[15:14])
                        panel_pkg::OP_READ: case (cmd[13:8])
                            {panel_pkg::FLD_MODE,  4'd0}: value <= {6'd0, mode0};
                            {panel_pkg::FLD_MODE,  4'd1}: value <= {6'd0, mode1};
                            {panel_pkg::FLD_MODE,  4'd2}: value <= {6'd0, mode2};
                            {panel_pkg::FLD_MODE,  4'd3}: value <= {6'd0, mode3};
                            {panel_pkg::FLD_MODE,  4'd4}: value <= {6'd0, mode4};
                            {panel_pkg::FLD_MODE,  4'd5}: value <= {6'd0, mode5};
                            {panel_pkg::FLD_LEVEL, 4'd0}: value <= level0;
                            {panel_pkg::FLD_LEVEL, 4'd1}: value <= level1;
                            {panel_pkg::FLD_LEVEL, 4'd2}: value <= level2;
                            {panel_pkg::FLD_LEVEL, 4'd3}: value <= level3;
                            {panel_pkg::FLD_LEVEL, 4'd4}: value <= level4;
                            {panel_pkg::FLD_LEVEL, 4'd5}: value <= level5;
                            {panel_pkg::FLD_RATE,  4'd0}: value <= rate0;
                            {panel_pkg::FLD_RATE,  4'd1}: value <= rate1;
                            {panel_pkg::FLD_RATE,  4'd2}: value <= rate2;
                            {panel_pkg::FLD_RATE,  4'd3}: value <= rate3;
                            {panel_pkg::FLD_RATE,  4'd4}: value <= rate4;
                            {panel_pkg::FLD_RATE,  4'd5}: value <= rate5;
                            default: status <= panel_pkg::NAK;
                        endcase
                        panel_pkg::OP_WRITE: case (cmd[13:8])
                            {panel_pkg::FLD_MODE,  4'd0}: mode0  <= panel_pkg::mode_t'(cmd[1:0]);
                            {panel_pkg::FLD_MODE,  4'd1}: mode1  <= panel_pkg::mode_t'(cmd[1:0]);
                            {panel_pkg::FLD_MODE,  4'd2}: mode2  <= panel_pkg::mode_t'(cmd[1:0]);
                            {panel_pkg::FLD_MODE,  4'd3}: mode3  <= panel_pkg::mode_t'(cmd[1:0]);
                            {panel_pkg::FLD_MODE,  4'd4}: mode4  <= panel_pkg::mode_t'(cmd[1:0]);
                            {panel_pkg::FLD_MODE,  4'd5}: mode5  <= panel_pkg::mode_t'(cmd[1:0]);
                            {panel_pkg::FLD_LEVEL, 4'd0}: level0 <= cmd[7:0];
                            {panel_pkg::FLD_LEVEL, 4'd1}: level1 <= cmd[7:0];
                            {panel_pkg::FLD_LEVEL, 4'd2}: level2 <= cmd[7:0];
                            {panel_pkg::FLD_LEVEL, 4'd3}: level3 <= cmd[7:0];
                            {panel_pkg::FLD_LEVEL, 4'd4}: level4 <= cmd[7:0];
                            {panel_pkg::FLD_LEVEL, 4'd5}: level5 <= cmd[7:0];
                            {panel_pkg::FLD_RATE,  4'd0}: rate0  <= cmd[7:0];
                            {panel_pkg::FLD_RATE,  4'd1}: rate1  <= cmd[7:0];
                            {panel_pkg::FLD_RATE,  4'd2}: rate2  <= cmd[7:0];
                            {panel_pkg::FLD_RATE,  4'd3}: rate3  <= cmd[7:0];
                            {panel_pkg::FLD_RATE,  4'd4}: rate4  <= cmd[7:0];
                            {panel_pkg::FLD_RATE,  4'd5}: rate5  <= cmd[7:0];
                            default: status <= panel_pkg::NAK;
                        endcase
                        panel_pkg::OP_WAIT: if (cmd[7:0] != 8'd0) begin
                            left  <= cmd[7:0];
                            state <= HOLD;
                        end
                        default: status <= panel_pkg::NAK;
                    endcase
                end
                HOLD: if (tick) begin
                    left <= left - 8'd1;
                    if (left == 8'd1) state <= SEND_STATUS;
                end
                SEND_STATUS: if (tx_ready) state <= SEND_DATA;
                SEND_DATA:   if (tx_ready) state <= TAKE;
                default:     state <= TAKE;
            endcase
        end
    end

    // ── 灯 0 ──
    logic [7:0] pwm_cnt0, blink_cnt0;
    logic       blink_on0;
    always_ff @(posedge clk) begin
        if (rst) begin
            pwm_cnt0 <= 8'd0; blink_cnt0 <= 8'd0; blink_on0 <= 1'b0; lamp[0] <= 1'b0;
        end else begin
            pwm_cnt0 <= pwm_cnt0 + 8'd1;
            if (mode0 != panel_pkg::LAMP_BLINK) begin
                blink_cnt0 <= 8'd0;
                blink_on0  <= 1'b0;
            end else if (tick) begin
                blink_cnt0 <= (blink_cnt0 >= rate0) ? 8'd0 : blink_cnt0 + 8'd1;
                if (blink_cnt0 >= rate0) blink_on0 <= !blink_on0;
            end
            case (mode0)
                panel_pkg::LAMP_OFF: lamp[0] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[0] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[0] <= (pwm_cnt0 < level0);
                default:             lamp[0] <= blink_on0;
            endcase
        end
    end

    // ── 灯 1 ──
    logic [7:0] pwm_cnt1, blink_cnt1;
    logic       blink_on1;
    always_ff @(posedge clk) begin
        if (rst) begin
            pwm_cnt1 <= 8'd0; blink_cnt1 <= 8'd0; blink_on1 <= 1'b0; lamp[1] <= 1'b0;
        end else begin
            pwm_cnt1 <= pwm_cnt1 + 8'd1;
            if (mode1 != panel_pkg::LAMP_BLINK) begin
                blink_cnt1 <= 8'd0;
                blink_on1  <= 1'b0;
            end else if (tick) begin
                blink_cnt1 <= (blink_cnt1 >= rate1) ? 8'd0 : blink_cnt1 + 8'd1;
                if (blink_cnt1 >= rate1) blink_on1 <= !blink_on1;
            end
            case (mode1)
                panel_pkg::LAMP_OFF: lamp[1] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[1] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[1] <= (pwm_cnt1 < level1);
                default:             lamp[1] <= blink_on1;
            endcase
        end
    end

    // ── 灯 2 ──
    logic [7:0] pwm_cnt2, blink_cnt2;
    logic       blink_on2;
    always_ff @(posedge clk) begin
        if (rst) begin
            pwm_cnt2 <= 8'd0; blink_cnt2 <= 8'd0; blink_on2 <= 1'b0; lamp[2] <= 1'b0;
        end else begin
            pwm_cnt2 <= pwm_cnt2 + 8'd1;
            if (mode2 != panel_pkg::LAMP_BLINK) begin
                blink_cnt2 <= 8'd0;
                blink_on2  <= 1'b0;
            end else if (tick) begin
                blink_cnt2 <= (blink_cnt2 >= rate2) ? 8'd0 : blink_cnt2 + 8'd1;
                if (blink_cnt2 >= rate2) blink_on2 <= !blink_on2;
            end
            case (mode2)
                panel_pkg::LAMP_OFF: lamp[2] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[2] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[2] <= (pwm_cnt2 < level2);
                default:             lamp[2] <= blink_on2;
            endcase
        end
    end

    // ── 灯 3 ──
    logic [7:0] pwm_cnt3, blink_cnt3;
    logic       blink_on3;
    always_ff @(posedge clk) begin
        if (rst) begin
            pwm_cnt3 <= 8'd0; blink_cnt3 <= 8'd0; blink_on3 <= 1'b0; lamp[3] <= 1'b0;
        end else begin
            pwm_cnt3 <= pwm_cnt3 + 8'd1;
            if (mode3 != panel_pkg::LAMP_BLINK) begin
                blink_cnt3 <= 8'd0;
                blink_on3  <= 1'b0;
            end else if (tick) begin
                blink_cnt3 <= (blink_cnt3 >= rate3) ? 8'd0 : blink_cnt3 + 8'd1;
                if (blink_cnt3 >= rate3) blink_on3 <= !blink_on3;
            end
            case (mode3)
                panel_pkg::LAMP_OFF: lamp[3] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[3] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[3] <= (pwm_cnt3 < level3);
                default:             lamp[3] <= blink_on3;
            endcase
        end
    end

    // ── 灯 4 ──
    logic [7:0] pwm_cnt4, blink_cnt4;
    logic       blink_on4;
    always_ff @(posedge clk) begin
        if (rst) begin
            pwm_cnt4 <= 8'd0; blink_cnt4 <= 8'd0; blink_on4 <= 1'b0; lamp[4] <= 1'b0;
        end else begin
            pwm_cnt4 <= pwm_cnt4 + 8'd1;
            if (mode4 != panel_pkg::LAMP_BLINK) begin
                blink_cnt4 <= 8'd0;
                blink_on4  <= 1'b0;
            end else if (tick) begin
                blink_cnt4 <= (blink_cnt4 >= rate4) ? 8'd0 : blink_cnt4 + 8'd1;
                if (blink_cnt4 >= rate4) blink_on4 <= !blink_on4;
            end
            case (mode4)
                panel_pkg::LAMP_OFF: lamp[4] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[4] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[4] <= (pwm_cnt4 < level4);
                default:             lamp[4] <= blink_on4;
            endcase
        end
    end

    // ── 灯 5 ──
    logic [7:0] pwm_cnt5, blink_cnt5;
    logic       blink_on5;
    always_ff @(posedge clk) begin
        if (rst) begin
            pwm_cnt5 <= 8'd0; blink_cnt5 <= 8'd0; blink_on5 <= 1'b0; lamp[5] <= 1'b0;
        end else begin
            pwm_cnt5 <= pwm_cnt5 + 8'd1;
            if (mode5 != panel_pkg::LAMP_BLINK) begin
                blink_cnt5 <= 8'd0;
                blink_on5  <= 1'b0;
            end else if (tick) begin
                blink_cnt5 <= (blink_cnt5 >= rate5) ? 8'd0 : blink_cnt5 + 8'd1;
                if (blink_cnt5 >= rate5) blink_on5 <= !blink_on5;
            end
            case (mode5)
                panel_pkg::LAMP_OFF: lamp[5] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[5] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[5] <= (pwm_cnt5 < level5);
                default:             lamp[5] <= blink_on5;
            endcase
        end
    end
endmodule
