// 一条一条地执行命令，每条执行完，送回两个字节的回音。
// 它不认识灯，只管两件事：给出写使能 wr；把 cfg 上读到的设定装进回音。
module cmd_exec #(
    parameter int N_LAMP = 4
) (
    input  logic                 clk,
    input  logic                 rst,
    input  logic                 tick,          // 节拍，WAIT 按它计时
    // 命令
    input  logic                 cmd_valid,
    output logic                 cmd_ready,
    input  panel_pkg::cmd_t      cmd,
    // 灯的设定
    output logic                 wr,            // 高一个周期：把 cmd 写进 cmd.lamp 那盏灯
    input  panel_pkg::lamp_cfg_t cfg,           // cmd.lamp 那盏灯现在的设定
    // 回音，一个字节一个字节地送
    output logic                 byte_valid,
    input  logic                 byte_ready,
    output logic [7:0]           byte_data
);
    typedef enum logic [1:0] {TAKE, HOLD, SEND_STATUS, SEND_DATA} state_t;

    state_t            state;
    panel_pkg::reply_t reply;
    logic [7:0]        left;                    // 还要等几个节拍
    logic              known;                   // 有这盏灯，也有这个设定
    logic [7:0]        value;                   // 读命令读到的值

    assign known = (32'(cmd.lamp) < N_LAMP) && (cmd.field != panel_pkg::FLD_NONE);

    assign cmd_ready  = (state == TAKE);
    assign wr         = (state == TAKE) && cmd_valid && known && (cmd.op == panel_pkg::OP_WRITE);
    assign byte_valid = (state == SEND_STATUS) || (state == SEND_DATA);
    assign byte_data  = (state == SEND_STATUS) ? reply.status : reply.data;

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
                SEND_STATUS: if (byte_ready) state <= SEND_DATA;
                SEND_DATA:   if (byte_ready) state <= TAKE;
                default:     state <= TAKE;
            endcase
        end
    end
endmodule
