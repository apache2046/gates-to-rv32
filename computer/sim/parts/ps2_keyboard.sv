// J3：PS/2 键盘，连同它的插头。每只脚一个端口，次序就是 6 芯小圆插头的编号：1 数据，2 空，3 地，4 是 5 V，5 时钟，6 空。
// 两根线都是开漏：键盘只会拉低或者松手，线要靠外面的电阻拉高。没有电阻，或者电阻接错了地方，线就升不起来，这里会报错。
// 测试台调用 type_text("…")：美式布局，扫描码第 2 套，大写和上排符号自动加 Shift；换行就是回车。
`timescale 1ns/1ps
module ps2_keyboard #(
    parameter realtime HALF = 40_000.0       // 半个时钟，40 微秒就是 12.5 kHz；标准是 10 – 16.7 kHz
) (
    inout wire p1_data,
    inout wire p2_nc,
    input wire p3_gnd,
    input wire p4_vcc,
    inout wire p5_clock,
    inout wire p6_nc
);
    logic dat_low = 1'b0, clk_low = 1'b0;
    assign p1_data  = dat_low ? 1'b0 : 1'bz;
    assign p5_clock = clk_low ? 1'b0 : 1'bz;

    task automatic frame(input logic [7:0] c);
        logic [10:0] f;
        begin
            if (p4_vcc !== 1'b1 || p3_gnd !== 1'b0) $fatal(1, "FAIL  键盘没有电");
            f = {1'b1, ~^c, c, 1'b0};
            for (int i = 0; i < 11; i++) begin
                dat_low = !f[i];
                #(HALF / 2.0);
                if (p5_clock !== 1'b1)  $fatal(1, "FAIL  键盘：松手以后，时钟线没有升上去（%b）", p5_clock);
                if (p1_data  !== f[i])  $fatal(1, "FAIL  键盘：数据线上是 %b，想送的是 %b", p1_data, f[i]);
                clk_low = 1'b1;
                #(HALF);
                clk_low = 1'b0;
                #(HALF / 2.0);
            end
            dat_low = 1'b0;
            #(HALF * 2.0);
        end
    endtask
    task automatic tap(input logic [15:0] c);                    // 按下，松开。高 8 位不是 0 就先送它（E0）
        begin
            if (c[15:8] != 8'h00) frame(c[15:8]);
            frame(c[7:0]);
            if (c[15:8] != 8'h00) frame(c[15:8]);
            frame(8'hf0);
            frame(c[7:0]);
        end
    endtask

    function automatic logic [8:0] scan(input logic [7:0] ch);   // {要不要 Shift, 扫描码}；0 = 没有这个字符
        case (ch)
            "`": scan = 9'h00e;  "1": scan = 9'h016;  "2": scan = 9'h01e;  "3": scan = 9'h026;  "4": scan = 9'h025;  "5": scan = 9'h02e;
            "6": scan = 9'h036;  "7": scan = 9'h03d;  "8": scan = 9'h03e;  "9": scan = 9'h046;  "0": scan = 9'h045;  "-": scan = 9'h04e;
            "=": scan = 9'h055;  "q": scan = 9'h015;  "w": scan = 9'h01d;  "e": scan = 9'h024;  "r": scan = 9'h02d;  "t": scan = 9'h02c;
            "y": scan = 9'h035;  "u": scan = 9'h03c;  "i": scan = 9'h043;  "o": scan = 9'h044;  "p": scan = 9'h04d;  "[": scan = 9'h054;
            "]": scan = 9'h05b;  "a": scan = 9'h01c;  "s": scan = 9'h01b;  "d": scan = 9'h023;  "f": scan = 9'h02b;  "g": scan = 9'h034;
            "h": scan = 9'h033;  "j": scan = 9'h03b;  "k": scan = 9'h042;  "l": scan = 9'h04b;  ";": scan = 9'h04c;  "'": scan = 9'h052;
            "z": scan = 9'h01a;  "x": scan = 9'h022;  "c": scan = 9'h021;  "v": scan = 9'h02a;  "b": scan = 9'h032;  "n": scan = 9'h031;
            "m": scan = 9'h03a;  ",": scan = 9'h041;  ".": scan = 9'h049;  "/": scan = 9'h04a;  " ": scan = 9'h029;  8'h0a: scan = 9'h05a;
            "~": scan = 9'h10e;  "!": scan = 9'h116;  "@": scan = 9'h11e;  "#": scan = 9'h126;  "$": scan = 9'h125;  "%": scan = 9'h12e;
            "^": scan = 9'h136;  "&": scan = 9'h13d;  "*": scan = 9'h13e;  "(": scan = 9'h146;  ")": scan = 9'h145;  "_": scan = 9'h14e;
            "+": scan = 9'h155;  "{": scan = 9'h154;  "}": scan = 9'h15b;  ":": scan = 9'h14c;  8'h22: scan = 9'h152;  "<": scan = 9'h141;
            ">": scan = 9'h149;  "?": scan = 9'h14a;  "|": scan = 9'h15d;  8'h5c: scan = 9'h05d;
            default: scan = 9'h000;
        endcase
    endfunction
    task automatic type_text(input string s);
        logic [7:0] ch;
        logic [8:0] k;
        for (int i = 0; i < s.len(); i++) begin
            ch = s[i];
            k  = (ch >= "A" && ch <= "Z") ? (scan(ch | 8'h20) | 9'h100) : scan(ch);        // 大写字母：小写的键加 Shift
            if (k == 9'h000) $fatal(1, "FAIL  键盘上没有这个字符：%h", ch);
            if (k[8]) frame(8'h12);
            tap({8'h00, k[7:0]});
            if (k[8]) begin
                frame(8'hf0);
                frame(8'h12);
            end
        end
    endtask
endmodule
