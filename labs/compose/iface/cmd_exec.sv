// 和 panel/rtl/cmd_exec.sv 做同一件事，两头的握手线各换成一个 interface 端口
module cmd_exec #(
    parameter int N_LAMP = 4
) (
    input  logic                 clk,
    input  logic                 rst,
    input  logic                 tick,          // 节拍，WAIT 按它计时
    stream_if.dst                cmds,
    output logic                 wr,            // 高一个周期：把 cmd 写进 cmd.lamp 那盏灯
    output panel_pkg::cmd_t      cmd,
    input  panel_pkg::lamp_cfg_t cfg,           // cmd.lamp 那盏灯现在的设定
    stream_if.src                bytes          // 回音，一个字节一个字节地送
);
    typedef enum logic [1:0] {TAKE, HOLD, SEND_STATUS, SEND_DATA} state_t;

    state_t            state;
    panel_pkg::reply_t reply;
    logic [7:0]        left;                    // 还要等几个节拍
    logic              known;                   // 有这盏灯，也有这个设定
    logic [7:0]        value;                   // 读命令读到的值

    assign cmd   = panel_pkg::cmd_t'(cmds.data);
    assign known = (32'(cmd.lamp) < N_LAMP) && (cmd.field != panel_pkg::FLD_NONE);

    assign cmds.ready  = (state == TAKE);
    assign wr          = (state == TAKE) && cmds.valid && known && (cmd.op == panel_pkg::OP_WRITE);
    assign bytes.valid = (state == SEND_STATUS) || (state == SEND_DATA);
    assign bytes.data  = (state == SEND_STATUS) ? reply.status : reply.data;

    always_comb begin
        case (cmd.field)
            panel_pkg::FLD_MODE:  value = {6'd0, cfg.mode};
            panel_pkg::FLD_LEVEL: value = cfg.level;
            default:              value = cfg.rate;
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= TAKE;
            reply <= '0;
            left  <= 8'd0;
        end else begin
            case (state)
                TAKE: if (cmds.valid) begin
                    state        <= SEND_STATUS;
                    reply.status <= panel_pkg::ACK;
                    reply.data   <= 8'd0;
                    case (cmd.op)
                        panel_pkg::OP_READ:
                            if (known) reply.data   <= value;
                            else       reply.status <= panel_pkg::NAK;
                        panel_pkg::OP_WRITE:
                            if (!known) reply.status <= panel_pkg::NAK;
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
                SEND_STATUS: if (bytes.ready) state <= SEND_DATA;
                SEND_DATA:   if (bytes.ready) state <= TAKE;
                default:     state <= TAKE;
            endcase
        end
    end
endmodule
