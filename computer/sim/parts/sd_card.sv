// 插在 J4 里的 microSD 卡。每个触点一个端口，次序就是触点的编号（SPI 模式里的叫法在后面）：
//   1 DAT2（不用）  2 DAT3 = 片选  3 CMD = 送进来的数据  4 VDD  5 CLK  6 VSS  7 DAT0 = 送出去的数据  8 DAT1（不用）
// 卡座上另外的几只脚（外壳、有没有插卡的开关）和卡没有关系，不在这里。
// 依据：SD Physical Layer Simplified Specification 3.01 的第 7 章（SPI 模式）。一张第二版的大卡，用扇区号寻址。
//   查：上电以后先空走 74 个时钟，片选和 CMD 都要是高的；CMD0、CMD8 的 CRC；初始化没有做完之前只许问那几条命令
//   认得的命令    0 8 16 17 24 55 58 和 ACMD41
// 内容：IMAGE 或 +sdcard=文件（$readmemh，每行一个字节）；没有装的地方是 00。
`timescale 1ns/1ps
module sd_card #(
    parameter     IMAGE   = "",
    parameter int SECTORS = 64
) (
    inout wire p1_dat2,
    input wire p2_dat3_cs,
    input wire p3_cmd_di,
    input wire p4_vdd,
    input wire p5_clk,
    input wire p6_vss,
    inout wire p7_dat0_do,
    inout wire p8_dat1
);
    localparam realtime tODLY = 14.0;                    // 时钟下降沿之后，数据最晚 14 ns 换好
    logic [7:0] mem [0:SECTORS*512-1];
    logic       q = 1'b1, drive = 1'b0;
    assign p7_dat0_do = drive ? q : 1'bz;

    string file;
    initial begin
        for (int i = 0; i < SECTORS * 512; i++) mem[i] = 8'h00;
        if (IMAGE != "") $readmemh(IMAGE, mem);
        if ($value$plusargs("sdcard=%s", file)) $readmemh(file, mem);
    end
    task automatic wrong(input string what);
        $fatal(1, "FAIL  存储卡：%0t，%s", $realtime, what);
    endtask

    // ── 要送出去的字节排在一个队里 ──
    logic [7:0] fifo [0:2047];
    int         wp = 0, rp = 0;
    task automatic say(input logic [7:0] b);
        fifo[wp % 2048] = b;
        wp++;
    endtask

    logic [7:0]  sh, sending = 8'hff;
    logic [47:0] cmd;
    logic [31:0] arg;
    logic [15:0] crc;
    int          bits = 0, have = 0, warm = 0, asked = 0, left = 0, at;
    logic        ready = 1'b0, app = 1'b0, was_app, token = 1'b0;
    int          reads = 0, writes = 0;                  // 给测试台看

    function automatic logic [7:0] crc7(input logic [39:0] d);
        logic [6:0] c;
        logic       inv;
        c = 7'd0;
        for (int i = 39; i >= 0; i--) begin
            inv = d[i] ^ c[6];
            c   = {c[5:0], 1'b0} ^ (inv ? 7'h09 : 7'h00);
        end
        crc7 = {c, 1'b1};
    endfunction
    function automatic logic [15:0] crc16(input logic [15:0] c0, input logic [7:0] d);
        logic [15:0] c;
        c = c0 ^ {d, 8'h00};
        for (int i = 0; i < 8; i++) c = c[15] ? ({c[14:0], 1'b0} ^ 16'h1021) : {c[14:0], 1'b0};
        crc16 = c;
    endfunction

    task automatic run_command();
        begin
            arg     = cmd[39:8];
            was_app = app;
            app     = 1'b0;
            if (warm < 74) wrong($sformatf("上电以后只空走了 %0d 个时钟，要 74 个", warm));
            if ((cmd[45:40] == 6'd0 || cmd[45:40] == 6'd8) && cmd[7:0] != crc7(cmd[47:8])) wrong($sformatf("命令 %0d 的 CRC 不对", cmd[45:40]));
            say(8'hff);                                  // 想一会儿再回答
            case (cmd[45:40])
                6'd0:  begin ready = 1'b0; asked = 0; say(8'h01); end
                6'd8:  begin say({7'd0, !ready}); say(8'h00); say(8'h00); say(8'h01); say(arg[7:0]); end
                6'd55: begin app = 1'b1; say({7'd0, !ready}); end
                6'd41: if (was_app) begin asked++; ready = (asked >= 3); say({7'd0, !ready}); end else say(8'h04);
                6'd58: begin say({7'd0, !ready}); say(ready ? 8'hc0 : 8'h00); say(8'hff); say(8'h80); say(8'h00); end
                6'd16: say(8'h00);
                6'd17: if (!ready) say(8'h05); else if (arg >= SECTORS) say(8'h20); else begin
                    reads++;
                    say(8'h00); say(8'hff); say(8'hff); say(8'hff); say(8'hfe);
                    crc = 16'd0;
                    for (int i = 0; i < 512; i++) begin
                        say(mem[arg * 512 + i]);
                        crc = crc16(crc, mem[arg * 512 + i]);
                    end
                    say(crc[15:8]); say(crc[7:0]);
                end
                6'd24: if (!ready) say(8'h05); else if (arg >= SECTORS) say(8'h20); else begin
                    say(8'h00);
                    at    = arg * 512;
                    token = 1'b1;
                end
                default: say(8'h04);                     // 不认识
            endcase
        end
    endtask

    task automatic take(input logic [7:0] b);
        begin
            if (token) begin                             // 等数据前面的 fe
                if (b == 8'hfe) begin token = 1'b0; left = 514; end
            end else if (left > 0) begin
                if (left > 2) mem[at + 514 - left] = b;
                left--;
                if (left == 0) begin                     // 收下了，然后忙一会儿
                    writes++;
                    say(8'h05); say(8'h00); say(8'h00); say(8'h00); say(8'h00);
                end
            end else if (have > 0 || b[7:6] == 2'b01) begin
                cmd = {cmd[39:0], b};
                have++;
                if (have == 6) begin
                    have = 0;
                    run_command();
                end
            end
        end
    endtask

    always @(posedge p5_clk) if (p4_vdd === 1'b1 && p6_vss === 1'b0) begin
        if (p2_dat3_cs === 1'b1) begin
            if (p3_cmd_di !== 1'b1 && warm < 74) wrong("空走的 74 个时钟里，CMD 应当是高的");
            warm++;
        end else begin
            sh = {sh[6:0], p3_cmd_di};
            bits++;
            if (bits == 8) begin
                bits    = 0;
                sending = 8'hff;
                take(sh);
                if (rp != wp) begin
                    sending = fifo[rp % 2048];
                    rp++;
                end
            end
        end
    end
    always @(negedge p5_clk) if (p2_dat3_cs === 1'b0) q <= #(tODLY) sending[7 - bits];
    always @(p2_dat3_cs) begin
        if (p2_dat3_cs === 1'b0 && p4_vdd === 1'b1) begin
            drive <= #(tODLY) 1'b1;
            q       = 1'b1;
            sending = 8'hff;
            bits    = 0;
            have    = 0;
        end else begin
            drive <= #(tODLY) 1'b0;
            rp = wp;                                     // 没有取完的不要了
        end
    end
endmodule
