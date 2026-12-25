// 整个系统的测试台，Icarus Verilog 用。比 Verilator 慢几百倍，好处是认得 x：没有复位的寄存器、没有写过的 RAM，读出来就是 x。
//   +hex=文件   程序（$readmemh 格式，每个数是一个 32 位的字；make hex-NAME 生成）
//   +vcd=文件   写波形          +max=N   最多仿真 N 个周期（默认 2000 万）
`timescale 1ns/1ps
module tb_soc;
    parameter int RAM_BYTES = 128 * 1024;
    localparam int BIT = 16;                            // 分频系数 1：一位 16 个周期

    logic              clk = 1'b0, rst = 1'b1, uart_rx = 1'b1, uart_tx, halt, reboot;
    logic [15:0]       halt_code;
    logic [31:0]       gpio_out;
    sys_pkg::perf_t    perf;
    sys_pkg::retire_t  ret;
    always #5 clk = ~clk;                               // 一个周期 10 ns

    soc_top #(.RAM_BYTES(RAM_BYTES)) dut (
        .clk, .rst, .uart_rx, .uart_tx, .gpio_in(32'd0), .gpio_out, .halt, .halt_code, .reboot, .perf, .ret,
        .spi_miso(1'b0), .spi_sck(), .spi_mosi(), .spi_cs_n(), .pwm_out(), .vga_ce(), .vga_hsync(), .vga_vsync(), .vga_de(), .vga_rgb(),
        .jtag_tck(1'b0), .jtag_tms(1'b0), .jtag_tdi(1'b0), .jtag_tdo()
    );

    string file;
    int    cycles = 0, retired = 0, max = 20_000_000;
    initial begin
        if (!$value$plusargs("hex=%s", file)) $fatal(1, "要给 +hex=程序");
        $readmemh(file, dut.u_ram.mem);
        void'($value$plusargs("max=%d", max));
        if ($value$plusargs("vcd=%s", file)) begin
            $dumpfile(file);
            $dumpvars(0, tb_soc);
        end
        repeat (5) @(posedge clk);
        @(negedge clk) rst = 1'b0;
    end

    // ── 终端：等起始位，在每一位的正中间看一眼 ──
    initial forever begin
        logic [7:0] b;
        @(negedge uart_tx);
        repeat (BIT / 2) @(posedge clk);
        for (int i = 0; i < 8; i++) begin
            repeat (BIT) @(posedge clk);
            b[i] = uart_tx;
        end
        repeat (BIT) @(posedge clk);
        if (uart_tx !== 1'b1) $display("（这一帧没有停止位）");
        else $write("%c", b);
    end

    always @(posedge clk) if (!rst) begin
        cycles <= cycles + 1;
        if (ret.valid) retired <= retired + 1;
        if (cycles == max) $fatal(1, "没有停机：到了 %0d 个周期", max);
    end
    always @(posedge halt) begin                        // 关机以后，等串口把最后几个字送完
        wait (dut.u_uart.all_sent);
        repeat (2 * BIT) @(posedge clk);
        if (halt_code != 0) $fatal(1, "程序报告出错，代码 %0d", halt_code);
        $display("[%0d 个周期，%0d 条指令]", cycles, retired);
        $finish(0);
    end
endmodule
