// 电阻、按键、开漏这些零件，数字仿真器认得多少？每一行都写出应当看到什么。
`timescale 1ns / 1ps

module tb_passive;
    supply1 vcc;
    supply0 gnd;
    int     bad = 0, n = 0;

    // 上拉电阻和按键
    wire btn;
    pull   #(.OHMS(10000)) r1 (vcc, btn);
    button sw1 (btn, gnd);

    // 开漏：两个器件共用一根线，谁都只会往下拉，抬起来靠电阻
    wire  od;
    logic a = 1'b0, b = 1'b0;
    pull #(.OHMS(2200), .RAIL(2)) r2 (od, vcc);
    assign od = a ? 1'b0 : 1'bz;
    assign od = b ? 1'b0 : 1'bz;

    // 线里串一个小电阻，那一头还有上拉。src 和 dst 两边都可以驱动
    wire  src, dst;
    logic d = 1'b0, oe = 1'b0, back = 1'b0, boe = 1'b0;
    assign src = oe ? d : 1'bz;
    assign dst = boe ? back : 1'bz;
    resistor #(.OHMS(33))  r3 (src, dst);
    pull     #(.OHMS(10000)) r4 (vcc, dst);

    // 隔着 1 kΩ 送信号，对面有 10 kΩ 上拉：真的电路是 0.3 V，算 0
    wire  rx;
    logic tx = 1'b1;
    wire  tx_pin = tx;
    resistor #(.OHMS(1000))  r5 (tx_pin, rx);
    pull     #(.OHMS(10000), .RAIL(2)) r6 (rx, vcc);

    // 470 Ω 送信号，220 Ω 接地，隔直电容接到插座：耳机里听到的是变化
    wire  p, tip;
    resistor #(.OHMS(470))   r7 (tx_pin, p);
    pull     #(.OHMS(220),   .RAIL(2)) r8 (p, gnd);
    coupling c1 (p, tip);
    pull     #(.OHMS(10000), .RAIL(2)) r9 (tip, gnd);

    // 两个 10 kΩ 分压：真的电路是一半电压，数字仿真器只会说不知道
    wire mid, open;
    pull #(.OHMS(10000)) r10 (vcc, mid);
    pull #(.OHMS(10000), .RAIL(2)) r11 (mid, gnd);

    task expect1(input logic v, input logic e, input string what);
        n++;
        if (v !== e) begin
            bad++;
            $display("  不对：%s 是 %b，应当是 %b", what, v, e);
        end
    endtask

    initial begin
        #1 expect1(btn, 1'b1, "按键松开");
        sw1.pressed = 1'b1;       #1 expect1(btn, 1'b0, "按键按下");
        sw1.pressed = 1'b0;       #1 expect1(btn, 1'b1, "按键又松开");
        expect1(od, 1'b1, "开漏线空闲");
        a = 1'b1;                 #1 expect1(od, 1'b0, "开漏线，一个往下拉");
        b = 1'b1;                 #1 expect1(od, 1'b0, "开漏线，两个往下拉");
        a = 1'b0; b = 1'b0;       #1 expect1(od, 1'b1, "开漏线，都松开");
        expect1(src, 1'b1, "隔着 33 Ω 看上拉");
        oe = 1'b1; d = 1'b0;      #1 expect1(dst, 1'b0, "隔着 33 Ω 驱动 0，压过上拉");
        d = 1'b1;                 #1 expect1(dst, 1'b1, "隔着 33 Ω 驱动 1");
        oe = 1'b0; boe = 1'b1;    #1 expect1(src, 1'b0, "从那一头回来的 0");
        oe = 1'b1;                #1 expect1(dst, 1'bx, "两头打架");
        oe = 1'b0; boe = 1'b0;
        tx = 1'b0;                #1 expect1(rx, 1'b0, "隔着 1 kΩ 的 0 压过 10 kΩ 上拉");
        expect1(tip, 1'b0, "声音，低");
        tx = 1'b1;                #1 expect1(rx, 1'b1, "隔着 1 kΩ 的 1");
        expect1(tip, 1'b1, "声音，高");
        expect1(mid, 1'bx, "两个 10 kΩ 分压");
        expect1(open, 1'bz, "什么也没有接的线");
        if (bad > 0) $fatal(1, "FAIL  passive：%0d 种情形里 %0d 种不对", n, bad);
        $display("PASS  passive：上拉、按键、开漏、串联电阻，%0d 种情形都对", n);
        $finish(0);
    end
endmodule
