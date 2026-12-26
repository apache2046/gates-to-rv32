// 给整块板通电，看灯。板子是 g1_board，从 KiCad 的网表自动写出来的；这里只扮演插座外面的东西，和一双眼睛。
//   +flip    USB-C 的插头翻过来插        +quick   复位芯片只等 0.5 ms（真的是 240 ms），晶振 0.1 ms 就起振
`timescale 1ns/1ps

module tb_boot;
    // ── 电脑那一头的 USB-C 插座 ── 它先看 CC 线：我这边一个上拉，对面要是有 5.1 kΩ 的下拉，线就停在中间，不高也不低。
    // 数字仿真里，两边一样弱、谁也压不过谁，就是 x。看到了，才把 5 V 送出去
    bit  flip;
    wire cc1, cc2, v5, dp, dm;
    wire gnd = 1'b0;
    assign (highz0, weak1) cc1 = 1'b1;
    assign (highz0, weak1) cc2 = 1'b1;
    pulldown (weak0) (dp);
    pulldown (weak0) (dm);
    logic plugged = 1'b0;
    wire  seen = plugged && ((flip ? cc2 : cc1) === 1'bx);
    assign v5  = seen ? 1'b1 : 1'bz;

`ifdef HAS_J2
    wire real red, green, blue;                                      // 屏幕那三只脚上是电压，不是 0 和 1
`endif
    g1_board board (
`ifdef HAS_J2
        .J2_1(red), .J2_2(green), .J2_3(blue),
`endif
        .J1_VBUS(v5), .J1_GND(gnd), .J1_DP(dp), .J1_DM(dm), .J1_CC1(cc1), .J1_CC2(cc2)
    );

    // ── 眼睛 ──
    task automatic log(input string s);
        $display("  %7.2f ms  %s", $realtime / 1.0e6, s);
    endtask
    // 都量在 U1 的引脚上：线断了、器件漏焊了，芯片那一头是什么样，看这里才知道
    wire v12 = board.U1.p5_vcc, v33 = board.U1.p22_spi_vccio1, clk = board.U1.p35_iot_46b_g0;
    wire rst_n = board.U1.p8_creset_b, done = board.U1.p7_cdone, ss = board.U1.p16_iob_35b_spi_ss;
    // 刚来电的那一瞬间，谁先动谁后动不算数；站稳了 1 µs 的才记下来
    always @(posedge v5)           log("USB 给了 5 V");
    always @(posedge v12)          #(1_000.0) if (v12 === 1'b1)   log("1.2 V 稳了");
    always @(posedge v33)          #(1_000.0) if (v33 === 1'b1)   log("3.3 V 稳了");
    always @(posedge rst_n)        #(1_000.0) if (rst_n === 1'b1) log("RST_N 升起来了，FPGA 开始配置");
    always @(posedge board.D3.lit) #(1_000.0) if (board.D3.lit)   log("DONE 灯亮了");
    initial begin
        repeat (3) @(posedge clk);                                   // 跳一下不算，那可能是上拉电阻
        log("25 MHz 起振了");
    end
    wire [2:0] rgb = {board.D1.red, board.D1.green, board.D1.blue};
    always @(rgb) if (rgb != 3'b000) log($sformatf("三色灯：红 %b 绿 %b 蓝 %b", rgb[2], rgb[1], rgb[0]));
`ifdef HAS_U4
    int    from = 0;                                                 // 电脑上的串口窗口：收满一行，打印一行
    string line;
    always begin
        board.U4.console.expect_text("\n", 1.0e12);
        line = "";
        for (; from < board.U4.console.heard - 1; from++) line = $sformatf("%s%c", line, board.U4.console.log[from]);
        from++;
        log({"串口：", line});
    end
`endif

    function automatic string level(input logic v);                  // 万用表：高、低、悬着、打架
        case (v)
            1'b1:    level = "1";
            1'b0:    level = "0";
            1'bz:    level = "悬空";
            default: level = "x";
        endcase
    endfunction
    int  bad = 0, ticks = 0;
    real wait_ms = 249.0;
    always @(posedge clk) ticks++;
    initial begin
        flip = $test$plusargs("flip") != 0;
        if (flip) $display("插头翻过来插");
        if ($test$plusargs("wave") != 0) begin
            $dumpfile("build/boot.vcd");
            $dumpvars(1, board);                                     // 板子上的每一根线，不进器件里面
        end
        #(10_000.0) plugged = 1'b1;
        if ($test$plusargs("quick") != 0) wait_ms = 8.0;
        #(wait_ms * 1.0e6);
        $display("量一量：5 V=%s  1.2 V=%s  3.3 V=%s  RST_N=%s  DONE=%s  flash 的片选=%s  时钟跳了 %0d 次", level(v5), level(v12),
                 level(v33), level(rst_n), level(done), level(ss), ticks);
        if (board.D3.lit !== 1'b1) begin bad++; $display("不对    DONE 灯没有亮"); end
        if (rgb !== 3'b010)        begin bad++; $display("不对    三色灯应当是绿的"); end
`ifdef HAS_J2
        if (board.U1.user) begin                                     // 装好了设计，颜色脚才有人推
            $display("屏幕上的白色：红 %.2f V，绿 %.2f V，蓝 %.2f V", red, green, blue);
            if (red < 0.63 || red > 0.77 || green < 0.63 || green > 0.77 || blue < 0.63 || blue > 0.77) begin bad++; $display("不对    白色应当是 0.7 V"); end
        end
`endif
        if (bad == 0) $display("PASS  板子起来了，两片存储器都答对了自己是谁");
        else          $display("FAIL  %0d 处不对", bad);
        $finish(0);
    end
endmodule
