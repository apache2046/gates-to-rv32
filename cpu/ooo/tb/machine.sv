// 一台只在仿真里存在的小计算机，给乱序的处理器用。地址和设备都和 cpu/dual/tb/machine.sv 相同，不同的只有访存口：
// 请求和回信分开。请求当个周期就收下：写马上生效，读马上取到数；读的回信要过几个周期才送出去，这期间还可以收别的请求。
// 于是几条取数可以同时在外面等，回来的先后也不一定。一个周期最多送一封回信。
//
// 运行时的参数：
//   +hex=文件    装进内存的程序                +irq=N      每隔 N 个周期额外请求一次定时器中断，直到处理器响应
//   +lat=N       每次读内存，回信都晚 N 个周期（默认 0：当个周期就回）
//   +miss=N      假想有一个 4 KiB 的数据 cache（直接映射，每行 32 字节）：不在里面的晚 N 个周期，同一行正在取的跟着它一起回来
//   +jitter=S    收不收、晚几个周期（0 – 7）都随机，S 是种子（只用来找错误）
`timescale 1ns/1ps
`ifndef CORE
`define CORE core_ooo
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
    logic        dreq_valid, dreq_we, dreq_ready, dresp_valid;
    logic [31:0] dreq_addr, dreq_wdata, dresp_data;
    logic [3:0]  dreq_wstrb, dreq_id, dresp_id;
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
    logic        d_ram, d_go;

    assign imem_rdata = {mem[{imem_addr[AW+1:3], 1'b1}], mem[{imem_addr[AW+1:3], 1'b0}]};
    assign d_go       = dreq_valid && dreq_ready;
    assign d_ram      = (dreq_addr - RAM_BASE) < 32'(4 * RAM_WORDS);
    assign d_rdata    = d_ram ? mem[dreq_addr[AW+1:2]] : dev_rdata;
    assign d_wstrb    = (d_go && dreq_we) ? dreq_wstrb : 4'b0000;

    always @(posedge clk) begin
        if (d_ram)
            for (int i = 0; i < 4; i++)
                if (d_wstrb[i]) mem[dreq_addr[AW+1:2]][8*i +: 8] <= dreq_wdata[8*i +: 8];
    end

    // ───────────────────────── 存储器：时间 ─────────────────────────
    // 写从不等：假设外面有足够深的写缓冲。读过、写过的行都留在假想的 cache 里；正在取的行，再有人要就跟着等
    int          lat = 0, miss = 0, jitter = 0, now = 0, need, rnd = 0;
    logic        rnd_ready = 1'b1;
    logic [26:0] line_tag [128];
    int          line_due [128];                         // 这一行什么时候取到
    logic        line_hit;

    logic [15:0] pend = '0;                              // 在外面等的读：编号 → 数据、什么时候回
    logic [31:0] pend_data [16];
    int          pend_due [16];
    logic        late;                                   // 有一封到了时候的信
    logic [3:0]  late_id;

    assign line_hit   = line_tag[dreq_addr[11:5]] == dreq_addr[31:5];
    assign dreq_ready = jitter == 0 || rnd_ready;
    always_comb begin
        if (jitter != 0)                    need = rnd;
        else if (!d_ram)                    need = 0;
        else if (miss != 0 && !line_hit)    need = miss;
        else if (miss != 0 && line_due[dreq_addr[11:5]] > now) need = line_due[dreq_addr[11:5]] - now;
        else                                need = lat;
    end
    always_comb begin                                    // 到了时候的里面，等得最久的先送
        late    = 1'b0;
        late_id = 4'd0;
        for (int i = 0; i < 16; i++)
            if (pend[i] && pend_due[i] <= now && (!late || pend_due[i] < pend_due[late_id])) begin
                late    = 1'b1;
                late_id = 4'(i);
            end
    end
    assign dresp_valid = late || (d_go && !dreq_we && need == 0);
    assign dresp_id    = late ? late_id : dreq_id;
    assign dresp_data  = !dresp_valid ? ~d_rdata : late ? pend_data[late_id] : d_rdata;     // 没有回信的时候故意给错的：谁提前来取，谁就会出错

    always @(posedge clk) begin
        now <= now + 1;
        if (late) pend[late_id] <= 1'b0;
        if (d_go && !dreq_we) begin
            if (pend[dreq_id]) $fatal(1, "FAIL  访存口：编号 %0d 的回信还没有来，又用它发了一次请求", dreq_id);
            if (need != 0 || late) begin                 // 这个周期已经有一封信要送，新来的往后排
                pend[dreq_id]      <= 1'b1;
                pend_data[dreq_id] <= d_rdata;
                pend_due[dreq_id]  <= now + ((need != 0) ? need : 1);
            end
        end
        if (d_go && d_ram && !line_hit) begin
            line_tag[dreq_addr[11:5]] <= dreq_addr[31:5];
            line_due[dreq_addr[11:5]] <= dreq_we ? now : now + need;
        end
        rnd       <= int'($urandom_range(7));
        rnd_ready <= $urandom_range(3) != 0;
        if (rst) pend <= '0;
    end

    initial begin
        void'($value$plusargs("lat=%d", lat));
        void'($value$plusargs("miss=%d", miss));
        if ($value$plusargs("jitter=%d", jitter)) void'($urandom(jitter));
        for (int i = 0; i < 128; i++) begin
            line_tag[i] = '1;
            line_due[i] = 0;
        end
        for (int i = 0; i < 16; i++) begin
            pend_data[i] = 32'd0;
            pend_due[i]  = 0;
        end
    end

    // ───────────────────────── 设备 ─────────────────────────
    logic [63:0] mtimecmp;
    logic        msip, irq_inject;
    int          irq_every = 0, since_irq = 0;

    assign irq_software = msip;
    assign irq_timer    = (mtime >= mtimecmp) || irq_inject;
    assign irq_external = 1'b0;

    always_comb begin
        case (dreq_addr)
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
                case (dreq_addr)
                    32'h0200_0000: msip            <= dreq_wdata[0];
                    32'h0200_4000: mtimecmp[31:0]  <= dreq_wdata;
                    32'h0200_4004: mtimecmp[63:32] <= dreq_wdata;
                    32'h0200_BFF8: mtime[31:0]     <= dreq_wdata;
                    32'h0200_BFFC: mtime[63:32]    <= dreq_wdata;
                    default: ;
                endcase
            end
            if (dreq_addr == 32'h1000_0000 && d_wstrb[0]) $write("%c", dreq_wdata[7:0]);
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
