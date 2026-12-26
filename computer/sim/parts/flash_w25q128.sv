// U2：SPI NOR flash，W25Q128JV-IQ，SOIC-8（208 mil）。每个引脚一个端口，次序就是引脚的编号。
// 依据：Winbond W25Q128JV 数据手册，Revision M，2024-12-24。它比真的芯片挑剔：违反时序就报错停下，不会“大概也能用”。
//   查：片选、数据相对 SCK 的建立和保持时间，SCK 的高低电平宽度，片选要高多久，上电和唤醒之后要等多久，
//       省电状态里只认 AB（FPGA 装完位流，最后一句话就是 B9，让它睡觉），单线命令期间 IO3（HOLD）不许是低电平
//   认得的命令：03 0B 6B EB  9F 05 35  06 04 02 20 D8  AB B9  66 99。连续读（EB 的模式位是 Ax）和 QPI（38）故意不认：
//   进了那两种状态，按一下复位键，FPGA 来取位流时说的话它就听不懂了，机器再也起不来，直到断电
// 内容：IMAGE 或 +flash=文件（$readmemh，每行一个 32 位的字，@ 后面是第几个字）；没有装的地方是 ff。
`timescale 1ns/1ps
module flash_w25q128 #(
    parameter     IMAGE = "",
    parameter int WORDS = 4 * 1024 * 1024,           // 16 MiB；仿真只用到开头一点的时候可以改小，更高的地址读出 ff
    parameter int SPEED = 1000                       // 擦和写按真的时间要等很久，除以它：0.4 ms 变成 0.4 us
) (
    input  wire p1_cs_n,
    inout  wire p2_do_io1,
    inout  wire p3_wp_n_io2,
    input  wire p4_gnd,
    inout  wire p5_di_io0,
    input  wire p6_clk,
    inout  wire p7_hold_n_io3,
    input  wire p8_vcc
);
    localparam realtime tSLCH = 3.0, tCHSH = 3.0, tDVCH = 1.0, tCHDX = 2.0, tCH = 3.4,
                        tSHSL1 = 10.0, tSHSL2 = 50.0, tCLQX = 1.5, tCLQV = 6.0, tSHQZ = 7.0,
                        tVSL = 20_000.0, tDP = 3_000.0, tRES1 = 3_000.0, tRST = 30_000.0, tPP = 400_000.0, tSE = 45_000_000.0, tBE = 150_000_000.0;
    localparam logic [23:0] JEDEC = 24'hef_40_18;

    logic [31:0] mem [0:WORDS-1];                    // 小端：第 0 个字节在第 7 – 0 位
    wire         cs_n = p1_cs_n, sck = p6_clk;
    wire  [3:0]  io   = {p7_hold_n_io3, p3_wp_n_io2, p2_do_io1, p5_di_io0};
    logic [3:0]  q = 4'd0, oe = 4'd0;
    assign p5_di_io0     = oe[0] ? q[0] : 1'bz;
    assign p2_do_io1     = oe[1] ? q[1] : 1'bz;
    assign p3_wp_n_io2   = oe[2] ? q[2] : 1'bz;
    assign p7_hold_n_io3 = oe[3] ? q[3] : 1'bz;

    string file;
    initial begin
        for (int i = 0; i < WORDS; i++) mem[i] = 32'hffff_ffff;
        if (IMAGE != "") $readmemh(IMAGE, mem);
        if ($value$plusargs("flash=%s", file)) $readmemh(file, mem);
    end

    function automatic logic [7:0] peek(input logic [23:0] a);
        logic [31:0] w;
        w = (int'(a[23:2]) < WORDS) ? mem[a[23:2]] : 32'hffff_ffff;
        peek = w[8*a[1:0] +: 8];
    endfunction

    // ── 状态 ──
    logic [7:0]  op = 8'd0, sr1 = 8'd0, mode;
    logic [23:0] addr, at;
    logic [7:0]  page [0:255];                       // 写入时先攒在这里
    logic        wel = 1'b0, asleep = 1'b0, rst_en = 1'b0, erase_or_write = 1'b0;
    int          n = 0, k, npage = 0;                // 片选低了以后，第几个 SCK
    int          commands = 0, reads = 0;            // 给测试台看
    realtime     t_on = -1.0e9, t_rise = 0, t_fall = 0, t_high = -1.0e9, t_low = 0, t_io = 0, t_ready = 0, busy_until = 0;

    task automatic wrong(input string what);
        begin
            $display("FAIL  flash：%0t，%s", $realtime, what);
            $fatal(1, "flash");
        end
    endtask

    initial begin
        $timeformat(-9, 1, " ns", 0);
        if (p8_vcc !== 1'b1 || p4_gnd !== 1'b0) begin
            wait (p8_vcc === 1'b1 && p4_gnd === 1'b0);
        end
        t_on    = $realtime;
        t_ready = t_on + tVSL;
    end

    // ── 时序检查 ── 没有电的时候，线上怎么跳都不要紧
    wire selected = (cs_n === 1'b0) && (p8_vcc === 1'b1);
    always @(io) begin
        t_io = $realtime;
        if (selected && oe == 4'd0 && n > 0 && t_io - t_rise < tCHDX) wrong("SCK 刚升起来，数据就变了");
    end
    always @(posedge sck) if (selected) begin
        if ($realtime - t_low < tSLCH)              wrong("片选刚拉低，SCK 就升起来了");
        if (oe == 4'd0 && $realtime - t_io < tDVCH) wrong("SCK 升起来的时候，数据还没有稳定");
        if (n > 0 && $realtime - t_fall < tCH)      wrong("SCK 低电平太短");
    end
    always @(negedge sck) if (selected && n > 0 && $realtime - t_rise < tCH) wrong("SCK 高电平太短");

    // 命令的每一段从第几个 SCK 开始
    function automatic int data_from(input logic [7:0] o);
        case (o)
            8'h03:   data_from = 32;
            8'h0b:   data_from = 40;
            8'h6b:   data_from = 40;
            8'heb:   data_from = 20;
            8'h9f, 8'h05, 8'h35: data_from = 8;
            default: data_from = 1 << 30;
        endcase
    endfunction

    always @(posedge sck) if (selected) begin
        t_rise = $realtime;
        if (n < 8) begin
            op = {op[6:0], io[0]};
            if ($isunknown(io[0]))                wrong("命令里有不定的位");
            if (io[3] === 1'b0)                   wrong("单线命令期间 IO3（HOLD）是低电平");
        end
        n = n + 1;
        if (n == 8) begin
            commands++;
            if (asleep && op != 8'hab) wrong($sformatf("还在省电状态里，就来了命令 %h", op));
            if ($realtime < busy_until && op != 8'h05) wrong($sformatf("还在擦或者写，就来了命令 %h", op));
            case (op)
                8'h03, 8'h0b, 8'h6b, 8'heb, 8'h9f, 8'h05, 8'h35, 8'h06, 8'h04, 8'h02, 8'h20, 8'hd8, 8'hab, 8'hb9, 8'h66, 8'h99: ;
                default: wrong($sformatf("不认识的命令 %h", op));
            endcase
            if (op != 8'h99) rst_en = 1'b0;
        end else if (n > 8) begin
            if (op == 8'heb) begin
                if (n <= 14)      addr = {addr[19:0], io};
                else if (n <= 16) mode = {mode[3:0], io};
                if (n == 16 && mode[7:4] !== 4'hf) wrong("EB 的模式位应当是 Fx");
            end else if (n <= 32) addr = {addr[22:0], io[0]};
            if ((op == 8'heb && n == 14) || (op != 8'heb && n == 32)) begin
                at = addr;
                if ($isunknown(addr)) wrong("地址里有不定的位");
            end
            if (op == 8'h02 && n > 32) begin
                page[(n - 33) / 8 % 256] = {page[(n - 33) / 8 % 256][6:0], io[0]};
                npage = n - 32;
            end
        end
    end

    // ── 数据在 SCK 下降沿之后送出来；还没有换好的那一小段是 x ──
    logic [7:0] b;
    always @(negedge sck) if (selected) begin
        t_fall = $realtime;
        if (n >= data_from(op) && !asleep) begin
            k = n - data_from(op);                   // 数据的第几个 SCK
            if (op == 8'heb || op == 8'h6b) begin
                b  = peek(at + 24'(k / 2));
                if (k == 0) reads++;
                oe <= #(tCLQX) 4'hf;
                q  <= #(tCLQX) 4'bxxxx;
                q  <= #(tCLQV) (k % 2 == 0) ? b[7:4] : b[3:0];
            end else begin
                case (op)
                    8'h9f:   b = JEDEC[8 * (2 - (k / 8) % 3) +: 8];
                    8'h05:   b = {6'd0, wel, $realtime < busy_until};
                    8'h35:   b = 8'h02;              // QE = 1：-IQ 这个型号出厂就固定
                    default: b = peek(at + 24'(k / 8));
                endcase
                if (k == 0) reads++;
                oe <= #(tCLQX) 4'b0010;
                q  <= #(tCLQX) 4'bxxxx;
                q  <= #(tCLQV) {2'b00, b[7 - k % 8], 1'b0};
            end
        end
    end

    always @(negedge cs_n) begin
        t_low = $realtime;
        if (p8_vcc === 1'b1) begin
            if ($realtime < t_on + tVSL) wrong("上电还不到 20 微秒，就来选它");
            if ($realtime < t_ready)     wrong("刚醒来或者刚复位，还没有准备好，就来选它");
            if ($realtime - t_high < (erase_or_write ? tSHSL2 : tSHSL1)) wrong("片选高得太短，上一条命令还没有结束");
        end
        erase_or_write = 1'b0;
        n = 0;
        npage = 0;
    end

    always @(posedge cs_n) if (p8_vcc === 1'b1) begin
        t_high = $realtime;
        oe <= #(tSHQZ) 4'd0;
        if (n > 0 && $realtime - t_rise < tCHSH) wrong("SCK 刚升起来，片选就放开了");
        if (n >= 8)
            case (op)
                8'hb9: begin asleep = 1'b1; t_ready = $realtime + tDP; end
                8'hab: begin asleep = 1'b0; t_ready = $realtime + tRES1; end
                8'h66: rst_en = 1'b1;
                8'h99: if (rst_en) begin wel = 1'b0; rst_en = 1'b0; t_ready = $realtime + tRST; end
                8'h06: begin wel = 1'b1; erase_or_write = 1'b1; end
                8'h04: wel = 1'b0;
                8'h20: begin
                    if (!wel) wrong("没有先发 06，擦不了");
                    for (int i = 0; i < 1024; i++)
                        if (int'({addr[23:12], 10'd0}) + i < WORDS) mem[int'({addr[23:12], 10'd0}) + i] = 32'hffff_ffff;
                    wel = 1'b0; erase_or_write = 1'b1; busy_until = $realtime + tSE / SPEED;
                end
                8'hd8: begin                         // 一次擦 64 KiB
                    if (!wel) wrong("没有先发 06，擦不了");
                    for (int i = 0; i < 16384; i++)
                        if (int'({addr[23:16], 14'd0}) + i < WORDS) mem[int'({addr[23:16], 14'd0}) + i] = 32'hffff_ffff;
                    wel = 1'b0; erase_or_write = 1'b1; busy_until = $realtime + tBE / SPEED;
                end
                8'h02: begin                         // 只能把 1 写成 0；到了一页的末尾，从这一页的开头接着写
                    if (!wel) wrong("没有先发 06，写不了");
                    for (int i = 0; i < npage / 8 && i < 256; i++) begin
                        at = {addr[23:8], 8'(addr[7:0] + 8'(i))};
                        if (int'(at[23:2]) < WORDS) mem[at[23:2]][8*at[1:0] +: 8] = peek(at) & page[i];
                    end
                    wel = 1'b0; erase_or_write = 1'b1; busy_until = $realtime + tPP / SPEED;
                end
                default: ;
            endcase
    end
endmodule
