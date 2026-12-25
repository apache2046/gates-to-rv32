// 灯控器的顶层，握手线换成 interface。电路和 panel/rtl/panel.sv 一样
module panel #(
    parameter int N_LAMP  = 4,                  // 几路灯，1 – 16
    parameter int CLK_HZ  = 25_000_000,
    parameter int BAUD    = 115_200,
    parameter int TICK_HZ = 64
) (
    input  logic              clk,
    input  logic              rst,
    input  logic              rx,
    output logic              tx,
    output logic [N_LAMP-1:0] lamp
);
    localparam int CLKS_PER_BIT = panel_pkg::clks_per_bit(CLK_HZ, BAUD);
    localparam int TICK_DIV     = CLK_HZ / TICK_HZ;

    if (N_LAMP < 1 || N_LAMP > panel_pkg::MAX_LAMP) begin : g_check_n
        $error("panel: N_LAMP must be 1 to 16");
    end
    if (CLKS_PER_BIT < 8 || panel_pkg::baud_err(CLK_HZ, BAUD) > 20) begin : g_check_baud
        $error("panel: this clock cannot make this baud rate within 2 percent");
    end

    logic                 rx_frame_err, rx_overrun, tick, wr;
    panel_pkg::cmd_t      cmd;
    panel_pkg::lamp_cfg_t cfg_sel;
    logic [N_LAMP-1:0][$bits(cfg_sel)-1:0] cfg;

    // 四捆线，每一捆只例化一次
    stream_if #(.W(8))          rx_bytes ();
    stream_if #(.W($bits(cmd))) new_cmds ();
    stream_if #(.W($bits(cmd))) cmds     ();
    stream_if #(.W(8))          tx_bytes ();

    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_rx (
        .clk, .rst, .rx,
        .valid(rx_bytes.valid), .ready(rx_bytes.ready), .data(rx_bytes.data),
        .frame_err(rx_frame_err), .overrun(rx_overrun)
    );

    cmd_rx u_cmd_rx (
        .clk, .rst, .byte_bad(rx_frame_err || rx_overrun),
        .bytes(rx_bytes), .cmds(new_cmds)
    );

    fifo #(.WIDTH($bits(cmd)), .DEPTH(8)) u_queue (
        .clk, .rst,
        .in_valid (new_cmds.valid), .in_ready (new_cmds.ready), .in_data (new_cmds.data),
        .out_valid(cmds.valid),     .out_ready(cmds.ready),     .out_data(cmds.data)
    );

    cmd_exec #(.N_LAMP(N_LAMP)) u_exec (
        .clk, .rst, .tick, .cmds(cmds), .wr, .cmd, .cfg(cfg_sel), .bytes(tx_bytes)
    );

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk, .rst,
        .valid(tx_bytes.valid), .ready(tx_bytes.ready), .data(tx_bytes.data), .tx
    );

    tick_gen #(.DIV(TICK_DIV)) u_tick (.clk, .rst, .tick);

    assign cfg_sel = cfg[cmd.lamp];

    for (genvar i = 0; i < N_LAMP; i++) begin : g_lamp
        lamp u_lamp (
            .clk, .rst, .tick,
            .wr(wr && cmd.lamp == 4'(i)), .cmd,
            .cfg(cfg[i]), .out(lamp[i])
        );
    end
endmodule
