// 灯控器，第二步的版本改成六路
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

    logic       rx_valid, rx_ready, rx_frame_err, rx_overrun;
    logic [7:0] rx_data;
    logic       in_valid, in_ready, cmd_valid, cmd_ready;
    logic       tx_valid, tx_ready;
    logic [7:0] tx_data;

    panel_pkg::cmd_t in_cmd, cmd;                   // 刚拼好的；排到队首、正在执行的

    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_rx (
        .clk(clk), .rst(rst), .rx(rx), .valid(rx_valid), .ready(rx_ready), .data(rx_data),
        .frame_err(rx_frame_err), .overrun(rx_overrun));

    fifo #(.WIDTH($bits(in_cmd)), .DEPTH(8)) u_queue (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_data(in_cmd),
        .out_valid(cmd_valid), .out_ready(cmd_ready), .out_data(cmd));

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk(clk), .rst(rst), .valid(tx_valid), .ready(tx_ready), .data(tx_data), .tx(tx));

    // ── 两个字节拼成一条命令 ──
    logic       have_first;                         // 前一半已经到了
    logic [7:0] first;

    assign rx_ready = !have_first || in_ready;
    assign in_valid = have_first && rx_valid;
    assign in_cmd   = panel_pkg::cmd_t'({first, rx_data});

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
    state_t               state;
    logic [7:0]           left;                     // 还要等几个节拍
    panel_pkg::reply_t    reply;
    panel_pkg::lamp_cfg_t cfg0, cfg1, cfg2, cfg3, cfg4, cfg5;   // 六盏灯的设定
    panel_pkg::lamp_cfg_t cfg_old, cfg_new;         // cmd.lamp 那盏灯：现在的，和改过之后的
    logic                 known;                    // 有这盏灯，也有这个设定
    logic [7:0]           value;

    assign known     = (cmd.lamp < 4'd6) && (cmd.field != panel_pkg::FLD_NONE);
    assign cmd_ready = (state == TAKE);
    assign tx_valid  = (state == SEND_STATUS) || (state == SEND_DATA);
    assign tx_data   = (state == SEND_STATUS) ? reply.status : reply.data;

    always_comb begin
        case (cmd.lamp)
            4'd0:    cfg_old = cfg0;
            4'd1:    cfg_old = cfg1;
            4'd2:    cfg_old = cfg2;
            4'd3:    cfg_old = cfg3;
            4'd4:    cfg_old = cfg4;
            default: cfg_old = cfg5;
        endcase
    end

    always_comb begin
        cfg_new = cfg_old;
        value   = 8'd0;
        case (cmd.field)
            panel_pkg::FLD_MODE: begin
                value         = {6'd0, cfg_old.mode};
                cfg_new.mode  = panel_pkg::mode_t'(cmd.data[1:0]);
            end
            panel_pkg::FLD_LEVEL: begin
                value         = cfg_old.level;
                cfg_new.level = cmd.data;
            end
            default: begin
                value         = cfg_old.rate;
                cfg_new.rate  = cmd.data;
            end
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= TAKE;
            left  <= 8'd0;
            reply <= '0;
            cfg0  <= '0;
            cfg1  <= '0;
            cfg2  <= '0;
            cfg3  <= '0;
            cfg4  <= '0;
            cfg5  <= '0;
        end else begin
            case (state)
                TAKE: if (cmd_valid) begin
                    state        <= SEND_STATUS;
                    reply.status <= panel_pkg::ACK;
                    reply.data   <= 8'd0;
                    case (cmd.op)
                        panel_pkg::OP_READ:
                            if (known) reply.data   <= value;
                            else       reply.status <= panel_pkg::NAK;
                        panel_pkg::OP_WRITE:
                            if (!known) reply.status <= panel_pkg::NAK;
                            else case (cmd.lamp)
                                4'd0:    cfg0 <= cfg_new;
                                4'd1:    cfg1 <= cfg_new;
                                4'd2:    cfg2 <= cfg_new;
                                4'd3:    cfg3 <= cfg_new;
                                4'd4:    cfg4 <= cfg_new;
                                default: cfg5 <= cfg_new;
                            endcase
                        panel_pkg::OP_WAIT:
                            if (cmd.data != 8'd0) begin
                                left  <= cmd.data;
                                state <= HOLD;
                            end
                        default: reply.status <= panel_pkg::NAK;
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
            if (cfg0.mode != panel_pkg::LAMP_BLINK) begin
                blink_cnt0 <= 8'd0;
                blink_on0  <= 1'b0;
            end else if (tick) begin
                blink_cnt0 <= (blink_cnt0 >= cfg0.rate) ? 8'd0 : blink_cnt0 + 8'd1;
                if (blink_cnt0 >= cfg0.rate) blink_on0 <= !blink_on0;
            end
            case (cfg0.mode)
                panel_pkg::LAMP_OFF: lamp[0] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[0] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[0] <= (pwm_cnt0 < cfg0.level);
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
            if (cfg1.mode != panel_pkg::LAMP_BLINK) begin
                blink_cnt1 <= 8'd0;
                blink_on1  <= 1'b0;
            end else if (tick) begin
                blink_cnt1 <= (blink_cnt1 >= cfg1.rate) ? 8'd0 : blink_cnt1 + 8'd1;
                if (blink_cnt1 >= cfg1.rate) blink_on1 <= !blink_on1;
            end
            case (cfg1.mode)
                panel_pkg::LAMP_OFF: lamp[1] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[1] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[1] <= (pwm_cnt1 < cfg1.level);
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
            if (cfg2.mode != panel_pkg::LAMP_BLINK) begin
                blink_cnt2 <= 8'd0;
                blink_on2  <= 1'b0;
            end else if (tick) begin
                blink_cnt2 <= (blink_cnt2 >= cfg2.rate) ? 8'd0 : blink_cnt2 + 8'd1;
                if (blink_cnt2 >= cfg2.rate) blink_on2 <= !blink_on2;
            end
            case (cfg2.mode)
                panel_pkg::LAMP_OFF: lamp[2] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[2] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[2] <= (pwm_cnt2 < cfg2.level);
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
            if (cfg3.mode != panel_pkg::LAMP_BLINK) begin
                blink_cnt3 <= 8'd0;
                blink_on3  <= 1'b0;
            end else if (tick) begin
                blink_cnt3 <= (blink_cnt3 >= cfg3.rate) ? 8'd0 : blink_cnt3 + 8'd1;
                if (blink_cnt3 >= cfg3.rate) blink_on3 <= !blink_on3;
            end
            case (cfg3.mode)
                panel_pkg::LAMP_OFF: lamp[3] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[3] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[3] <= (pwm_cnt3 < cfg3.level);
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
            if (cfg4.mode != panel_pkg::LAMP_BLINK) begin
                blink_cnt4 <= 8'd0;
                blink_on4  <= 1'b0;
            end else if (tick) begin
                blink_cnt4 <= (blink_cnt4 >= cfg4.rate) ? 8'd0 : blink_cnt4 + 8'd1;
                if (blink_cnt4 >= cfg4.rate) blink_on4 <= !blink_on4;
            end
            case (cfg4.mode)
                panel_pkg::LAMP_OFF: lamp[4] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[4] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[4] <= (pwm_cnt4 < cfg4.level);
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
            if (cfg5.mode != panel_pkg::LAMP_BLINK) begin
                blink_cnt5 <= 8'd0;
                blink_on5  <= 1'b0;
            end else if (tick) begin
                blink_cnt5 <= (blink_cnt5 >= cfg5.rate) ? 8'd0 : blink_cnt5 + 8'd1;
                if (blink_cnt5 >= cfg5.rate) blink_on5 <= !blink_on5;
            end
            case (cfg5.mode)
                panel_pkg::LAMP_OFF: lamp[5] <= 1'b0;
                panel_pkg::LAMP_ON:  lamp[5] <= 1'b1;
                panel_pkg::LAMP_DIM: lamp[5] <= (pwm_cnt5 < cfg5.level);
                default:             lamp[5] <= blink_on5;
            endcase
        end
    end
endmodule
