// 一台只在仿真里存在的小计算机：处理器 + 一片存储器 + 三个设备。
// 两个测试台都用它：tb_cpu.sv（Icarus）和 sim_main.cpp（Verilator）。
//
// 装哪一颗处理器由宏 CORE 指定（编译时 -DCORE=core_pipe），参数写在 CORE_PARAMS 里。
// 处理器的存储器接口有两种，端口的名字是约定好的：
//   · 默认：取指口 imem_*、访存口 dmem_* 各一个，给出地址，当个周期就读到数据；
//   · 定义了 ONE_PORT：只有一个口 mem_*，取指和访存共用，用 valid / ready 握手，存储器可以让它等。
// 有中断输入的处理器，端口叫 irq_software、irq_timer、irq_external、mtime；没有也不要紧（.* 只接有的）。
//
// 地址（和 QEMU 的 virt 机器一样）：
//   RAM          从 0 开始，64 KiB；定义了 PLATFORM 时从 0x8000_0000 开始，1 MiB
//   0x0010_0000  关机口：写 0x5555 正常结束；写 (代码 << 16) | 0x3333 带着错误代码结束
//   0x0200_0000  CLINT：+0 msip，+0x4000 mtimecmp，+0xBFF8 mtime（后两个是 64 位）
//   0x1000_0000  串口：往 +0 写一个字节，就打印一个字符；从 +5 读状态，总是“可以发”
//
// 运行时的参数：
//   +hex=文件   装进 RAM 的程序（每行一个 32 位的十六进制数）
//   +lat=N      只对 ONE_PORT：每次访问先等 N 个周期（默认 0：当个周期就应答）
//   +jitter=S   只对 ONE_PORT：等待改成 0 – 7 之间的随机数，S 是种子
//   +irq=N      每隔 N 个周期额外请求一次定时器中断，直到处理器响应
`timescale 1ns/1ps
`ifndef CORE
`define CORE core_single
`endif
`ifndef CORE_PARAMS
`define CORE_PARAMS
`endif
module machine (
    input  logic            clk,
    input  logic            rst,
    output logic            halt,          // 处理器执行到了 ebreak
    output logic            illegal,       // 处理器遇到了不认识的指令
    output logic            finished,      // 这个周期退休的是写关机口的那条指令
    output logic [31:0]     exit_code,     // 程序交出的代码，0 是正常
    output rv_pkg::retire_t ret            // 退休口
);
`ifdef PLATFORM
    localparam logic [31:0] RAM_BASE  = 32'h8000_0000;
    localparam int          RAM_WORDS = 262144;
`else
    localparam logic [31:0] RAM_BASE  = 32'h0000_0000;
    localparam int          RAM_WORDS = 16384;
`endif
    localparam int          AW        = $clog2(RAM_WORDS);

    // ───────────────────────── 处理器 ─────────────────────────
`ifdef ONE_PORT
    logic        mem_valid, mem_ready;
    logic [31:0] mem_addr, mem_wdata, mem_rdata;
    logic [3:0]  mem_wstrb;
`else
    logic [31:0] imem_addr, imem_rdata;
    logic [31:0] dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]  dmem_wstrb;
    logic        dmem_re;
`endif
    logic        irq_software, irq_timer, irq_external;
    logic [63:0] mtime;

    `CORE #(.RESET_PC(RAM_BASE) `CORE_PARAMS) dut (.*);

    // ───────────────────────── 存储器 ─────────────────────────
    // 访存的一侧：地址、数据、写哪几个字节（全 0 就是不写）。读是组合的，写在时钟沿生效
    logic [31:0] mem [RAM_WORDS];
    logic [31:0] d_addr, d_wdata, d_rdata, dev_rdata;
    logic [3:0]  d_wstrb;
    logic        d_ram;

    assign d_ram   = (d_addr - RAM_BASE) < 32'(4 * RAM_WORDS);
    assign d_rdata = d_ram ? mem[d_addr[AW+1:2]] : dev_rdata;

    always @(posedge clk) begin
        if (d_ram)
            for (int i = 0; i < 4; i++)
                if (d_wstrb[i]) mem[d_addr[AW+1:2]][8*i +: 8] <= d_wdata[8*i +: 8];
    end

`ifdef ONE_PORT
    // 一个口，握手：处理器拉高 mem_valid 并保持地址不变，等到 mem_ready 为 1 的那个周期，这次访问就完成了
    int lat = 0, jitter = 0, waited = 0, target = 0;

    assign mem_ready = mem_valid && (waited >= target);
    assign d_addr    = mem_addr;
    assign d_wdata   = mem_wdata;
    assign d_wstrb   = mem_ready ? mem_wstrb : 4'b0000;
    assign mem_rdata = mem_ready ? d_rdata : 'x;    // 没准备好的时候故意给出 x：谁提前来取，谁就会出错

    always @(posedge clk) begin
        if (rst || mem_ready) begin
            waited <= 0;
            target <= (jitter != 0) ? int'($urandom_range(7)) : lat;
        end else if (mem_valid) begin
            waited <= waited + 1;
        end
    end
    initial begin
        void'($value$plusargs("lat=%d", lat));
        if ($value$plusargs("jitter=%d", jitter)) void'($urandom(jitter));
    end
`else
    // 两个口：取指和访存互不相干，同一个周期里可以各读各的
    assign imem_rdata = mem[imem_addr[AW+1:2]];
    assign d_addr     = dmem_addr;
    assign d_wdata    = dmem_wdata;
    assign d_wstrb    = dmem_wstrb;
    assign dmem_rdata = d_rdata;
`endif

    // ───────────────────────── 设备 ─────────────────────────
    logic [63:0] mtimecmp;
    logic        msip, irq_inject;
    int          irq_every = 0, since_irq = 0;

    assign irq_software = msip;
    assign irq_timer    = (mtime >= mtimecmp) || irq_inject;
    assign irq_external = 1'b0;

    always_comb begin
        case (d_addr)
            32'h0200_0000: dev_rdata = {31'b0, msip};
            32'h0200_4000: dev_rdata = mtimecmp[31:0];
            32'h0200_4004: dev_rdata = mtimecmp[63:32];
            32'h0200_BFF8: dev_rdata = mtime[31:0];
            32'h0200_BFFC: dev_rdata = mtime[63:32];
            32'h1000_0004: dev_rdata = 32'h0000_6000;       // 串口的 +5 号字节：发送器空着
            default:       dev_rdata = 32'd0;
        endcase
    end

    always @(posedge clk) begin
        if (rst) begin
            mtime      <= 64'd0;
            mtimecmp   <= '1;
            msip       <= 1'b0;
            irq_inject <= 1'b0;
        end else begin
            mtime <= mtime + 64'd1;
            if (d_wstrb == 4'b1111) begin
                case (d_addr)
                    32'h0200_0000: msip            <= d_wdata[0];
                    32'h0200_4000: mtimecmp[31:0]  <= d_wdata;
                    32'h0200_4004: mtimecmp[63:32] <= d_wdata;
                    32'h0200_BFF8: mtime[31:0]     <= d_wdata;
                    32'h0200_BFFC: mtime[63:32]    <= d_wdata;
                    default: ;
                endcase
            end
            if (d_addr == 32'h1000_0000 && d_wstrb[0]) $write("%c", d_wdata[7:0]);
            // 随机测试用：定期插进一次中断请求，处理器响应了才撤掉
            since_irq <= (since_irq + 1 >= irq_every) ? 0 : since_irq + 1;
            if (irq_every != 0 && since_irq + 1 >= irq_every) irq_inject <= 1'b1;
            else if (ret.valid && ret.intr)                   irq_inject <= 1'b0;
        end
    end

    // 关机口看的是退休口而不是总线：流水线里，写总线的时候后面几条指令已经在路上了，要等这条指令退休才算数
    assign finished  = !rst && ret.valid && ret.mem_wmask == 4'b1111
                       && ret.mem_addr == 32'h0010_0000
                       && (ret.mem_wdata[15:0] == 16'h5555 || ret.mem_wdata[15:0] == 16'h7777
                           || ret.mem_wdata[15:0] == 16'h3333);
    assign exit_code = (ret.mem_wdata[15:0] != 16'h3333)  ? 32'd0 :
                       (ret.mem_wdata[31:16] == 16'd0)    ? 32'd1 : {16'b0, ret.mem_wdata[31:16]};

    // ───────────────────────── 装入程序 ─────────────────────────
    string       hex_file;
    int          fhex, nwords;
    logic [31:0] word;

    initial begin
        void'($value$plusargs("irq=%d", irq_every));
        for (int i = 0; i < RAM_WORDS; i++) mem[i] = 32'd0;
        if (!$value$plusargs("hex=%s", hex_file)) $fatal(1, "用 +hex=文件 指定要运行的程序");
        fhex = $fopen(hex_file, "r");
        if (fhex == 0) $fatal(1, "打不开 %s", hex_file);
        nwords = 0;
        while ($fscanf(fhex, "%h", word) == 1) begin
            mem[nwords] = word;
            nwords = nwords + 1;
        end
        $fclose(fhex);
    end
endmodule
