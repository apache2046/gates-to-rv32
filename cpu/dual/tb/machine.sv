// 一台只在仿真里存在的小计算机，给一个周期能退休两条指令的处理器用（双发射、乱序）。
// 和 cpu/tb/machine.sv 是同一台机器：同样的地址，同样的设备。不同的地方有三处：
//   · 取指口一次给 8 字节，也就是两条指令；
//   · 退休口有两个，ret0 是程序里靠前的那条；
//   · 访存口可以让处理器等。等多久由一个只管时间、不管数据的小模型决定，数据永远是对的。
//
// 运行时的参数：
//   +hex=文件    装进内存的程序                +irq=N      每隔 N 个周期额外请求一次定时器中断，直到处理器响应
//   +lat=N       每次读内存都多等 N 个周期（默认 0：当个周期就有）
//   +miss=N      假想有一个 4 KiB 的数据 cache（直接映射，每行 32 字节）：不在里面的多等 N 个周期
//   +jitter=S    等待改成 0 – 7 之间的随机数，写也要等，S 是种子（只用来找错误）
`timescale 1ns/1ps
`ifndef CORE
`define CORE core_dual
`endif
`ifndef CORE_PARAMS
`define CORE_PARAMS
`endif
module machine (
    input  logic            clk,
    input  logic            rst,
    output logic            halt,          // 处理器执行到了 ebreak
    output logic            illegal,
    output logic            finish0,       // 这个周期退休的第一条 / 第二条，是写关机口的那条指令
    output logic            finish1,
    output logic [31:0]     exit_code,     // 程序交出的代码，0 是正常
    output rv_pkg::retire_t ret0,
    output rv_pkg::retire_t ret1,
    output perf_t perf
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
    logic [31:0] imem_addr;
    logic [63:0] imem_rdata;
    logic [31:0] dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]  dmem_wstrb;
    logic        dmem_re, dmem_ready;
    logic        irq_software, irq_timer, irq_external;
    logic [63:0] mtime;

`ifdef GATES
    `CORE dut (.*);                                          // 综合出来的网表没有参数，综合时已经定好了
`else
    `CORE #(.RESET_PC(RAM_BASE), .RAM_BYTES(32'(4 * RAM_WORDS)) `CORE_PARAMS) dut (.*);
`endif

    // ───────────────────────── 存储器：数据 ─────────────────────────
    logic [31:0] mem [RAM_WORDS];
    logic [31:0] d_rdata, dev_rdata;
    logic [3:0]  d_wstrb;
    logic        d_ram, d_req;

    assign imem_rdata = {mem[{imem_addr[AW+1:3], 1'b1}], mem[{imem_addr[AW+1:3], 1'b0}]};
    assign d_ram      = (dmem_addr - RAM_BASE) < 32'(4 * RAM_WORDS);
    assign d_rdata    = d_ram ? mem[dmem_addr[AW+1:2]] : dev_rdata;
    assign d_req      = dmem_re || dmem_wstrb != 4'b0000;
    assign d_wstrb    = dmem_ready ? dmem_wstrb : 4'b0000;
    assign dmem_rdata = dmem_ready ? d_rdata : ~d_rdata;     // 没准备好的时候故意给错的：谁提前来取，谁就会出错

    always @(posedge clk) begin
        if (d_ram)
            for (int i = 0; i < 4; i++)
                if (d_wstrb[i]) mem[dmem_addr[AW+1:2]][8*i +: 8] <= dmem_wdata[8*i +: 8];
    end

    // ───────────────────────── 存储器：时间 ─────────────────────────
    // 写从不等：假设外面有足够深的写缓冲。读过、写过的行都留在假想的 cache 里
    int          lat = 0, miss = 0, jitter = 0, waited = 0, rnd = 0, need;
    logic [26:0] line_tag [128];
    logic        line_hit;

    assign line_hit = line_tag[dmem_addr[11:5]] == dmem_addr[31:5];
    always_comb begin
        if (jitter != 0)                              need = rnd;
        else if (!dmem_re || !d_ram)                  need = 0;
        else if (miss != 0 && !line_hit)              need = miss;
        else                                          need = lat;
    end
    assign dmem_ready = d_req && waited >= need;

    always @(posedge clk) begin
        if (rst || !d_req || dmem_ready) waited <= 0;
        else                             waited <= waited + 1;
        if (dmem_ready) begin
            rnd <= int'($urandom_range(7));
            if (d_ram) line_tag[dmem_addr[11:5]] <= dmem_addr[31:5];
        end
    end

    // 握手的规矩：请求没有得到应答之前不许变，也不许撤
    logic        p_wait = 1'b0;
    logic [68:0] p_req;
    always @(posedge clk) begin
        p_wait <= !rst && d_req && !dmem_ready;
        p_req  <= {dmem_re, dmem_wstrb, dmem_addr, dmem_wdata};
        if (!rst && p_wait && (!d_req || p_req[68:32] != {dmem_re, dmem_wstrb, dmem_addr} || (!dmem_re && p_req[31:0] != dmem_wdata)))
            $fatal(1, "FAIL  访存口：请求还没有得到应答就变了，地址 %08x", dmem_addr);
    end

    initial begin
        void'($value$plusargs("lat=%d", lat));
        void'($value$plusargs("miss=%d", miss));
        if ($value$plusargs("jitter=%d", jitter)) void'($urandom(jitter));
        for (int i = 0; i < 128; i++) line_tag[i] = '1;
    end

    // ───────────────────────── 设备 ─────────────────────────
    logic [63:0] mtimecmp;
    logic        msip, irq_inject;
    int          irq_every = 0, since_irq = 0;

    assign irq_software = msip;
    assign irq_timer    = (mtime >= mtimecmp) || irq_inject;
    assign irq_external = 1'b0;

    always_comb begin
        case (dmem_addr)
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
                case (dmem_addr)
                    32'h0200_0000: msip            <= dmem_wdata[0];
                    32'h0200_4000: mtimecmp[31:0]  <= dmem_wdata;
                    32'h0200_4004: mtimecmp[63:32] <= dmem_wdata;
                    32'h0200_BFF8: mtime[31:0]     <= dmem_wdata;
                    32'h0200_BFFC: mtime[63:32]    <= dmem_wdata;
                    default: ;
                endcase
            end
            if (dmem_addr == 32'h1000_0000 && d_wstrb[0]) $write("%c", dmem_wdata[7:0]);
            since_irq <= (since_irq + 1 >= irq_every) ? 0 : since_irq + 1;
            if (irq_every != 0 && since_irq + 1 >= irq_every)                 irq_inject <= 1'b1;
            else if ((ret0.valid && ret0.intr) || (ret1.valid && ret1.intr))  irq_inject <= 1'b0;
        end
    end

    // 关机口看的是退休口而不是总线：要等这条指令真的执行完才算数
    function automatic logic is_finish(input logic [31:0] addr, input logic [3:0] mask, input logic [15:0] code);
        is_finish = mask == 4'b1111 && addr == 32'h0010_0000 && (code == 16'h5555 || code == 16'h7777 || code == 16'h3333);
    endfunction
    logic [31:0] fin_data;
    assign finish0   = !rst && ret0.valid && is_finish(ret0.mem_addr, ret0.mem_wmask, ret0.mem_wdata[15:0]);
    assign finish1   = !rst && ret1.valid && is_finish(ret1.mem_addr, ret1.mem_wmask, ret1.mem_wdata[15:0]);
    assign fin_data  = finish0 ? ret0.mem_wdata : ret1.mem_wdata;
    assign exit_code = (fin_data[15:0] != 16'h3333) ? 32'd0 : (fin_data[31:16] == 16'd0) ? 32'd1 : {16'b0, fin_data[31:16]};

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
