// 串口灯控器的顶层：检查参数，算出分频，把零件接起来。这里没有自己的逻辑。
//   电脑发来两个字节一条命令，排进队列，一条一条执行；每条回两个字节。格式见 panel_pkg.sv。
module panel #(
    parameter int N_LAMP  = 4,                  // 几路灯，1 – 16
    parameter int CLK_HZ  = 25_000_000,         // 时钟频率
    parameter int BAUD    = 115_200,            // 串口波特率
    parameter int TICK_HZ = 64                  // 每秒几个节拍：闪烁和 WAIT 按它计时
) (
    input  logic              clk,
    input  logic              rst,
    input  logic              rx,
    output logic              tx,
    output logic [N_LAMP-1:0] lamp
);
    localparam int CLKS_PER_BIT = panel_pkg::clks_per_bit(CLK_HZ, BAUD);
    localparam int TICK_DIV     = CLK_HZ / TICK_HZ;
    localparam int QUEUE        = 8;            // 最多排队等几条命令，2 的幂

    if (N_LAMP < 1 || N_LAMP > panel_pkg::MAX_LAMP) begin : g_check_n
        $error("panel: N_LAMP must be 1 to 16");
    end
    if (CLKS_PER_BIT < 8 || panel_pkg::baud_err(CLK_HZ, BAUD) > 20) begin : g_check_baud
        $error("panel: this clock cannot make this baud rate within 2 percent");
    end

    logic       rx_valid, rx_ready, rx_frame_err, rx_overrun;
    logic [7:0] rx_data;
    logic       tx_valid, tx_ready;
    logic [7:0] tx_data;
    logic       in_valid, in_ready, cmd_valid, cmd_ready;
    logic       tick, wr;

    panel_pkg::cmd_t      in_cmd, cmd;                  // 刚拼好的；排到队首、正在执行的
    panel_pkg::lamp_cfg_t cfg_sel;                      // cmd.lamp 那盏灯现在的设定

    // 全部灯的设定排成一列。写成二维向量，不写成“结构体的数组”：后一种 Yosys 自带的读入器会读错
    logic [N_LAMP-1:0][$bits(cfg_sel)-1:0] cfg;

    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_rx (
        .clk, .rst, .rx,
        .valid(rx_valid), .ready(rx_ready), .data(rx_data),
        .frame_err(rx_frame_err), .overrun(rx_overrun)
    );

    cmd_rx u_cmd_rx (
        .clk, .rst,
        .byte_valid(rx_valid), .byte_ready(rx_ready), .byte_data(rx_data),
        .byte_bad(rx_frame_err || rx_overrun),
        .cmd_valid(in_valid), .cmd_ready(in_ready), .cmd(in_cmd)
    );

    fifo #(.WIDTH($bits(in_cmd)), .DEPTH(QUEUE)) u_queue (
        .clk, .rst,
        .in_valid, .in_ready, .in_data(in_cmd),
        .out_valid(cmd_valid), .out_ready(cmd_ready), .out_data(cmd)
    );

    cmd_exec #(.N_LAMP(N_LAMP)) u_exec (
        .clk, .rst, .tick,
        .cmd_valid, .cmd_ready, .cmd,
        .wr, .cfg(cfg_sel),
        .byte_valid(tx_valid), .byte_ready(tx_ready), .byte_data(tx_data)
    );

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk, .rst,
        .valid(tx_valid), .ready(tx_ready), .data(tx_data), .tx
    );

    tick_gen #(.DIV(TICK_DIV)) u_tick (.clk, .rst, .tick);

    assign cfg_sel = cfg[cmd.lamp];             // 没有这盏灯的时候读到什么都不要紧，cmd_exec 不会用

    for (genvar i = 0; i < N_LAMP; i++) begin : g_lamp
        lamp u_lamp (
            .clk, .rst, .tick,
            .wr(wr && cmd.lamp == 4'(i)), .cmd,
            .cfg(cfg[i]), .out(lamp[i])
        );
    end
endmodule
