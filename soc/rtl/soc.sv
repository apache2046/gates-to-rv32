// 片上系统：处理器核、一块 RAM、串口、定时器和 8 个输出引脚，由地址译码连在一起。
//
//   0x0000_0000 – 0x0000_FFFF   RAM，64 KiB：程序和数据都在这里
//   0x1000_0000                 串口：写 = 发送一个字节
//   0x1000_0004                 串口状态：第 0 位为 1 表示现在可以发送
//   0x2000_0000 – 0x2000_000F   定时器：mtime、mtimecmp（见 timer.sv）
//   0x3000_0000                 GPIO：低 8 位接到 gpio 引脚
module soc #(
    parameter int RAM_WORDS    = 16384,        // RAM 的大小，以 32 位的字计
    parameter     RAM_INIT     = "",           // 上电时装进 RAM 的程序（$readmemh 格式）；仿真时也可以用 +hex=文件
    parameter bit RAM_SYNC     = 1'b0,         // 1 = RAM 在时钟下降沿读写，能映射成 FPGA 的块 RAM（第 16 章）
    parameter int CLKS_PER_BIT = 16            // 串口每一位占多少个时钟周期
) (
    input  logic       clk,
    input  logic       rst,
    output logic       uart_txd,
    output logic [7:0] gpio,
    // 以下三个只在仿真里用
    output logic       halt,                   // 程序执行了 ebreak
    output logic       retired,                // 这一拍有一条指令执行完
    output rv_pkg::retire_t ret
);
    localparam int AW = $clog2(RAM_WORDS);

    // ───────────────────────── 处理器核 ─────────────────────────
    logic [31:0] imem_addr, imem_rdata;
    logic [31:0] dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]  dmem_wstrb;
    logic        dmem_re, illegal, irq_timer;

    rv32_core u_core (.*);

    assign retired = ret.valid;

    // ───────────────────────── 地址译码：看最高 4 位 ─────────────────────────
    logic sel_ram, sel_uart, sel_timer, sel_gpio;
    assign sel_ram   = (dmem_addr[31:28] == 4'h0);
    assign sel_uart  = (dmem_addr[31:28] == 4'h1);
    assign sel_timer = (dmem_addr[31:28] == 4'h2);
    assign sel_gpio  = (dmem_addr[31:28] == 4'h3);

    // ───────────────────────── RAM：取指口和访存口各读一处，访存口还能写 ─────────────────────────
    logic [31:0] ram_rdata;

    ram #(.WORDS(RAM_WORDS), .INIT(RAM_INIT), .SYNC(RAM_SYNC)) u_ram (
        .clk,
        .iaddr  (imem_addr[AW+1:2]),
        .irdata (imem_rdata),
        .daddr  (dmem_addr[AW+1:2]),
        .drdata (ram_rdata),
        .wstrb  (sel_ram ? dmem_wstrb : 4'b0000),
        .wdata  (dmem_wdata)
    );

    // ───────────────────────── 串口 ─────────────────────────
    logic uart_ready, uart_valid;
    assign uart_valid = sel_uart && !dmem_addr[2] && dmem_wstrb[0];       // 往 0x1000_0000 写

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_uart (
        .clk, .rst,
        .valid (uart_valid),
        .data  (dmem_wdata[7:0]),
        .ready (uart_ready),
        .tx    (uart_txd)
    );

    // ───────────────────────── 定时器 ─────────────────────────
    logic [31:0] timer_rdata;

    timer u_timer (
        .clk, .rst,
        .we    (sel_timer && dmem_wstrb == 4'b1111),
        .addr  (dmem_addr[3:2]),
        .wdata (dmem_wdata),
        .rdata (timer_rdata),
        .irq   (irq_timer)
    );

    // ───────────────────────── GPIO ─────────────────────────
    always_ff @(posedge clk) begin
        if (rst)                             gpio <= 8'd0;
        else if (sel_gpio && dmem_wstrb[0])  gpio <= dmem_wdata[7:0];
    end

    // ───────────────────────── 读：谁被选中，就把谁的数据交给处理器 ─────────────────────────
    always_comb begin
        if (sel_ram)        dmem_rdata = ram_rdata;
        else if (sel_uart)  dmem_rdata = dmem_addr[2] ? {31'd0, uart_ready} : 32'd0;
        else if (sel_timer) dmem_rdata = timer_rdata;
        else if (sel_gpio)  dmem_rdata = {24'd0, gpio};
        else                dmem_rdata = 32'd0;
    end

    // 这些信号、这些地址位在本设计里用不上（比如没有哪个外设关心“正在读”）；明说出来，免得静态检查报警
    logic unused;
    assign unused = &{1'b0, dmem_re, illegal, imem_addr[31:AW+2], imem_addr[1:0], dmem_addr[27:AW+2], dmem_addr[1:0]};
endmodule
