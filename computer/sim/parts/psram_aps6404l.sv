// U3：8 MiB 的 QSPI PSRAM，APS6404L-3SQR，SOP-8（150 mil）。每个引脚一个端口，次序就是引脚的编号。
// 依据：AP Memory APS6404L-3SQR 数据手册，Rev. 2.3，2020-04-30。它比真的芯片挑剔：违反规矩就报错停下。
// 引脚、命令都一样的替代品：Lyontek LY68L6400、乐鑫 ESP-PSRAM64H，还有 APS6404L 自己的 3SQN 型号。这里按最严的查：
//   片选两次之间至少高 50 ns（APS6404L 是 18），最后一个 SCK 上升沿之后片选至少保持 20 ns（APS6404L 是 3）；
//   一次读写不许跨过 1 KiB 的页（APS6404L-3SQR 可以跨一次）。
//   查：片选一次最多低 8 微秒（真的芯片这时会丢数据，而且不告诉你），上面这些时间，建立、保持时间，SCK 的高低电平；
//       第一条命令之前，片选高、SCK 低，要连着 150 微秒没有人动过。板子上 SCK 有上拉电阻，FPGA 装位流的时候它还在跳，
//       所以这 150 微秒要从芯片复位完、自己把 SCK 拉低的时候算起，不是从上电算起；然后要先 66、99 复位
//   认得的命令    SPI 模式：03 0B EB 02 38  35 66 99 C0 9F        QPI 模式：0B EB 02 38  F5 66 99 C0
// 上电以后内容是乱的：从来没有写过的地方读出 x。
`timescale 1ns/1ps
module psram_aps6404l #(
    parameter int      WORDS = 2 * 1024 * 1024,      // 8 MiB
    parameter realtime tCEM  = 8_000.0               // 标准温度等级 8 微秒；扩展温度等级（105 °C）是 4 微秒
) (
    input  wire p1_ce_n,
    inout  wire p2_so_sio1,
    inout  wire p3_sio2,
    input  wire p4_vss,
    inout  wire p5_si_sio0,
    input  wire p6_clk,
    inout  wire p7_sio3,
    input  wire p8_vdd
);
    localparam realtime tPU = 150_000.0, tCPH = 50.0, tCSP = 2.5, tCHD = 20.0, tSP = 2.0, tHD = 2.0, tCH = 3.375,
                        tKOH = 1.5, tACLK = 6.0, tHZ = 6.0, tRST = 50.0;

    logic [31:0] mem [0:WORDS-1];                    // 小端：第 0 个字节在第 7 – 0 位
    wire         ce_n = p1_ce_n, clk = p6_clk;
    wire  [3:0]  io   = {p7_sio3, p3_sio2, p2_so_sio1, p5_si_sio0};
    logic [3:0]  q = 4'd0, oe = 4'd0;
    assign p5_si_sio0 = oe[0] ? q[0] : 1'bz;
    assign p2_so_sio1 = oe[1] ? q[1] : 1'bz;
    assign p3_sio2    = oe[2] ? q[2] : 1'bz;
    assign p7_sio3    = oe[3] ? q[3] : 1'bz;

    logic [7:0]  op = 8'd0, sh, b;
    logic [23:0] addr, at;
    logic        qpi = 1'b0, rst_en = 1'b0, was_reset = 1'b0, wrap32 = 1'b0, is_read, is_write;
    logic        calm = 1'b0, started = 1'b0;        // 现在片选高、SCK 低；这样安静地过了 150 微秒
    realtime     t_calm = 0;
    int          n = 0, a_from, a_to, d_from, k;     // 第几个 SCK；地址、数据从第几个开始
    int          commands = 0, crossed;
    realtime     t_on = -1.0e9, t_rise = 0, t_fall = 0, t_high = -1.0e9, t_io = 0, t_ready = 0, longest = 0;
    realtime     t_low = -1.0;                       // 片选什么时候落下的；−1：来电以后还没有低过

    task automatic wrong(input string what);
        begin
            $display("FAIL  psram：%0t，%s", $realtime, what);
            $fatal(1, "psram");
        end
    endtask

    initial begin
        $timeformat(-9, 1, " ns", 0);
        if (p8_vdd !== 1'b1 || p4_vss !== 1'b0) begin
            wait (p8_vdd === 1'b1 && p4_vss === 1'b0);
        end
        t_on    = $realtime;
    end
    always @(clk or ce_n or p8_vdd) begin
        if (calm && $realtime - t_calm >= tPU) started <= 1'b1;
        if (p8_vdd !== 1'b1)                   started <= 1'b0;
        calm   <= (p8_vdd === 1'b1) && (ce_n === 1'b1) && (clk === 1'b0);
        t_calm <= $realtime;
    end

    wire selected = (ce_n === 1'b0) && (p8_vdd === 1'b1);          // 没有电的时候，线上怎么跳都不要紧
    // 来电的时候，片选靠上拉电阻跟着电源一起升起来，那之前的“低”不算；要是一直低着不升起来，就从来电这一刻算起
    always @(p8_vdd) t_low = (p8_vdd === 1'b1 && ce_n !== 1'b1) ? $realtime : -1.0;
    always @(io) begin
        t_io = $realtime;
        if (selected && oe == 4'd0 && n > 0 && t_io - t_rise < tHD) wrong("SCK 刚升起来，数据就变了");
    end
    always @(posedge clk) if (selected) begin
        if ($realtime - t_low < tCSP)              wrong("片选刚拉低，SCK 就升起来了");
        if (oe == 4'd0 && $realtime - t_io < tSP)  wrong("SCK 升起来的时候，数据还没有稳定");
        if (n > 0 && $realtime - t_fall < tCH)     wrong("SCK 低电平太短");
        if (t_low >= 0 && $realtime - t_low > tCEM) wrong("片选低得太久，超过了 tCEM：里面的数据开始丢了");
    end

    // 地址的下一个字节。默认一直往上走；用 C0 切换过之后在 32 个字节里打转
    task automatic step_addr();
        begin
            if (wrap32) at = {at[23:5], 5'(at[4:0] + 5'd1)};
            else begin
                if (&at[9:0]) crossed++;
                at = at + 24'd1;
            end
        end
    endtask

    always @(posedge clk) if (selected) begin
        t_rise = $realtime;
        if (crossed != 0) wrong("一次读写跨过了 1 KiB 的页：不是每一种都行");         // 走到了页外面，还要接着读写
        if (!qpi && n < 8)     op = {op[6:0], io[0]};
        else if (qpi && n < 2) op = {op[3:0], io};
        n = n + 1;
        if (n == (qpi ? 2 : 8)) begin                // 命令收齐了
            commands++;
            if ($isunknown(op)) wrong("命令里有不定的位");
            is_read  = 1'b0;
            is_write = 1'b0;
            a_from   = n;
            a_to     = n;
            d_from   = n;
            case (op)
                8'h03: begin is_read  = 1'b1; a_to = 32; d_from = 32; if (qpi) wrong("QPI 模式里没有命令 03"); end
                8'h0b: begin is_read  = 1'b1; a_to = qpi ? 8 : 32; d_from = qpi ? 12 : 40; end
                8'heb: begin is_read  = 1'b1; a_to = qpi ? 8 : 14; d_from = qpi ? 14 : 20; end
                8'h02: begin is_write = 1'b1; a_to = qpi ? 8 : 32; d_from = a_to; end
                8'h38: begin is_write = 1'b1; a_to = qpi ? 8 : 14; d_from = a_to; end
                8'h9f: begin a_to = 32; d_from = 32; if (qpi) wrong("QPI 模式里没有命令 9F"); end
                8'h35: if (qpi)  wrong("已经在 QPI 模式里，又来了 35");
                8'hf5: if (!qpi) wrong("在 SPI 模式里，来了 F5");
                8'h66, 8'h99, 8'hc0: ;
                default: wrong($sformatf("不认识的命令 %h", op));
            endcase
            if (!was_reset && op != 8'h66 && op != 8'h99) wrong("上电以后还没有复位（66、99），就来了别的命令");
            if (op != 8'h99) rst_en = 1'b0;
        end else if (n > a_from && n <= a_to) begin  // 地址
            addr = (qpi || op == 8'heb || op == 8'h38) ? {addr[19:0], io} : {addr[22:0], io[0]};
            if (n == a_to) begin
                at = {1'b0, addr[22:0]};
                if ($isunknown(addr[22:0])) wrong("地址里有不定的位");
            end
        end else if (is_write && n > d_from) begin   // 要写的数据，收满一个字节写一个
            k = n - d_from;
            if (qpi || op == 8'h38) begin
                sh = {sh[3:0], io};
                if (k % 2 == 0) begin mem[at[22:2]][8*at[1:0] +: 8] = sh; step_addr(); end
            end else begin
                sh = {sh[6:0], io[0]};
                if (k % 8 == 0) begin mem[at[22:2]][8*at[1:0] +: 8] = sh; step_addr(); end
            end
        end
    end

    always @(negedge clk) if (selected) begin
        t_fall = $realtime;
        if (n > 0 && t_fall - t_rise < tCH) wrong("SCK 高电平太短");
        if (is_read && n >= d_from) begin
            k = n - d_from;
            if (qpi || op == 8'heb) begin
                if (k > 0 && k % 2 == 0) step_addr();
                b  = mem[at[22:2]][8*at[1:0] +: 8];
                oe <= #(tKOH) 4'hf;
                q  <= #(tKOH) 4'bxxxx;
                q  <= #(tACLK) (k % 2 == 0) ? b[7:4] : b[3:0];
            end else begin
                if (k > 0 && k % 8 == 0) step_addr();
                b  = mem[at[22:2]][8*at[1:0] +: 8];
                oe <= #(tKOH) 4'b0010;
                q  <= #(tKOH) 4'bxxxx;
                q  <= #(tACLK) {2'b00, b[7 - k % 8], 1'b0};
            end
        end else if (op == 8'h9f && !qpi && n >= 32) begin      // 厂商 0D，合格标记 5D
            k  = n - 32;
            b  = (k / 8 == 0) ? 8'h0d : (k / 8 == 1) ? 8'h5d : 8'h55;
            oe <= #(tKOH) 4'b0010;
            q  <= #(tACLK) {2'b00, b[7 - k % 8], 1'b0};
        end
    end

    always @(negedge ce_n) begin
        if (p8_vdd === 1'b1) begin
            t_low = $realtime;
            if (!started && !(calm && $realtime - t_calm >= tPU)) wrong("第一次来选它之前，片选高、SCK 低没有连着保持 150 微秒");
            if ($realtime < t_ready)         wrong("刚复位，还没有准备好，就来选它");
            if ($realtime - t_high < tCPH)   wrong("片选高得太短");
        end
        n        = 0;
        crossed  = 0;
        is_read  = 1'b0;
        is_write = 1'b0;
    end

    always @(posedge ce_n) if (p8_vdd === 1'b1) begin
        t_high = $realtime;
        oe <= #(tHZ) 4'd0;
        if (t_low >= 0 && t_high - t_low > longest) longest = t_high - t_low;
        if (t_low >= 0 && t_high - t_low > tCEM) wrong("片选低得太久，超过了 tCEM：里面的数据开始丢了");
        if (n > 0 && t_high - t_rise < tCHD)    wrong("SCK 刚升起来，片选就放开了");
        if (n == (qpi ? 2 : 8))
            case (op)
                8'h35: qpi = 1'b1;
                8'hf5: qpi = 1'b0;
                8'hc0: wrap32 = !wrap32;
                8'h66: rst_en = 1'b1;
                8'h99: if (rst_en) begin
                    qpi = 1'b0; wrap32 = 1'b0; rst_en = 1'b0; was_reset = 1'b1;
                    t_ready = $realtime + tRST;
                end
                default: ;
            endcase
    end
endmodule
