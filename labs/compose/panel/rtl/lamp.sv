// 一盏灯：自己存着自己的设定，自己决定亮不亮。要几盏灯，就例化几份。
module lamp (
    input  logic                 clk,
    input  logic                 rst,
    input  logic                 tick,
    input  logic                 wr,            // 高一个周期：把 cmd.data 写进 cmd.field 说的那个设定
    input  panel_pkg::cmd_t      cmd,
    output panel_pkg::lamp_cfg_t cfg,
    output logic                 out
);
    logic [7:0] pwm_cnt;                        // DIM：不停地转圈，数得比 level 小就亮
    logic [7:0] blink_cnt;                      // BLINK：过了几个节拍
    logic       blink_on;
    logic       blink_end;

    always_ff @(posedge clk) begin
        if (rst) begin
            cfg <= '0;
        end else if (wr) begin
            case (cmd.field)
                panel_pkg::FLD_MODE:  cfg.mode  <= panel_pkg::mode_t'(cmd.data[1:0]);
                panel_pkg::FLD_LEVEL: cfg.level <= cmd.data;
                panel_pkg::FLD_RATE:  cfg.rate  <= cmd.data;
                default: ;
            endcase
        end
    end

    // 用 >= 而不用 ==：闪到一半 rate 被改小了，也照样会翻
    assign blink_end = (blink_cnt >= cfg.rate);

    always_ff @(posedge clk) begin
        if (rst) begin
            pwm_cnt   <= 8'd0;
            blink_cnt <= 8'd0;
            blink_on  <= 1'b0;
        end else begin
            pwm_cnt <= pwm_cnt + 8'd1;
            if (cfg.mode != panel_pkg::LAMP_BLINK) begin
                blink_cnt <= 8'd0;
                blink_on  <= 1'b0;
            end else if (tick) begin
                blink_cnt <= blink_end ? 8'd0 : blink_cnt + 8'd1;
                blink_on  <= blink_on ^ blink_end;
            end
        end
    end

    always_ff @(posedge clk) begin              // 送出芯片的信号从触发器里出来，没有毛刺
        if (rst) out <= 1'b0;
        else begin
            case (cfg.mode)
                panel_pkg::LAMP_OFF: out <= 1'b0;
                panel_pkg::LAMP_ON:  out <= 1'b1;
                panel_pkg::LAMP_DIM: out <= (pwm_cnt < cfg.level);
                default:             out <= blink_on;
            endcase
        end
    end
endmodule
