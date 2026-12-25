// 灯控器，第三步：一盏灯是一个模块，要几盏由参数决定
module panel #(
    parameter int N_LAMP  = 4,                      // 几路灯，1 – 16
    parameter int CLK_HZ  = 25_000_000,             // 时钟频率
    parameter int BAUD    = 115_200,                // 串口波特率
    parameter int TICK_HZ = 64                      // 每秒几个节拍
) (
    input  logic              clk,
    input  logic              rst,
    input  logic              rx,
    output logic              tx,
    output logic [N_LAMP-1:0] lamp
);
    localparam int CLKS_PER_BIT = CLK_HZ / BAUD;
    localparam int TICK_DIV     = CLK_HZ / TICK_HZ;

    if (N_LAMP < 1 || N_LAMP > panel_pkg::MAX_LAMP) begin : g_check_n
        $error("panel: N_LAMP must be 1 to 16");
    end

    typedef enum logic [1:0] {TAKE, HOLD, SEND_STATUS, SEND_DATA} state_t;

    logic       rx_valid, rx_ready, rx_frame_err, rx_overrun;
    logic [7:0] rx_data;
    logic       in_valid, in_ready, cmd_valid, cmd_ready;
    logic       tx_valid, tx_ready;
    logic [7:0] tx_data;
    logic       tick;

    panel_pkg::cmd_t in_cmd, cmd;                   // 刚拼好的；排到队首、正在执行的

    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_rx (
        .clk, .rst, .rx, .valid(rx_valid), .ready(rx_ready), .data(rx_data),
        .frame_err(rx_frame_err), .overrun(rx_overrun));

    fifo #(.WIDTH($bits(in_cmd)), .DEPTH(8)) u_queue (
        .clk, .rst, .in_valid, .in_ready, .in_data(in_cmd),
        .out_valid(cmd_valid), .out_ready(cmd_ready), .out_data(cmd));

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk, .rst, .valid(tx_valid), .ready(tx_ready), .data(tx_data), .tx);

    tick_gen #(.DIV(TICK_DIV)) u_tick (.clk, .rst, .tick);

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

    // ── N_LAMP 盏灯 ──
    logic                 wr;                       // 高一个周期：把 cmd 写进 cmd.lamp 那盏灯
    panel_pkg::lamp_cfg_t cfg_sel;                  // cmd.lamp 那盏灯现在的设定

    // 全部灯的设定排成一列。写成二维向量，不写成“结构体的数组”：后一种 Yosys 自带的读入器会读错
    logic [N_LAMP-1:0][$bits(cfg_sel)-1:0] cfg;

    assign cfg_sel = cfg[cmd.lamp];

    for (genvar i = 0; i < N_LAMP; i++) begin : g_lamp
        lamp u_lamp (
            .clk, .rst, .tick,
            .wr(wr && cmd.lamp == 4'(i)), .cmd,
            .cfg(cfg[i]), .out(lamp[i])
        );
    end

    // ── 执行命令 ──
    state_t            state;
    logic [7:0]        left;                        // 还要等几个节拍
    panel_pkg::reply_t reply;
    logic              known;                       // 有这盏灯，也有这个设定
    logic [7:0]        value;

    assign known     = (32'(cmd.lamp) < N_LAMP) && (cmd.field != panel_pkg::FLD_NONE);
    assign cmd_ready = (state == TAKE);
    assign wr        = (state == TAKE) && cmd_valid && known && (cmd.op == panel_pkg::OP_WRITE);
    assign tx_valid  = (state == SEND_STATUS) || (state == SEND_DATA);
    assign tx_data   = (state == SEND_STATUS) ? reply.status : reply.data;

    always_comb begin
        case (cmd.field)
            panel_pkg::FLD_MODE:  value = {6'd0, cfg_sel.mode};
            panel_pkg::FLD_LEVEL: value = cfg_sel.level;
            default:              value = cfg_sel.rate;
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= TAKE;
            left  <= 8'd0;
            reply <= '0;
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
                SEND_STATUS: if (tx_ready) state <= SEND_DATA;
                SEND_DATA:   if (tx_ready) state <= TAKE;
                default:     state <= TAKE;
            endcase
        end
    end
endmodule
