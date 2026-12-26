// 复位小板插在一颗芯片旁边：给电，量复位线低了多久；按一下键；看灯。板子 reset 是从 KiCad 的网表写出来的。
`timescale 1ns/1ps
module tb_reset;
    logic power = 1'b0;
    wire  v33 = power ? 1'b1 : 1'bz, gnd = 1'b0, rst_n;
    reset board (.J1_1(v33), .J1_2(gnd), .J1_3(rst_n));

    int  bad = 0;
    task automatic see(input logic want_line, input logic want_lamp, input string when_);
        $display("  %7.2f ms  %s：复位线 %b，红灯 %b", $realtime / 1.0e6, when_, rst_n, board.D1.lit);
        if (rst_n !== want_line || board.D1.lit !== want_lamp) begin
            bad++;
            $display("  不对          应当是：复位线 %b，红灯 %b", want_line, want_lamp);
        end
    endtask

    realtime t0;
    initial begin
        #(1_000_000.0) power = 1'b1;
        t0 = $realtime;
        #(1_000_000.0) see(1'b0, 1'b1, "刚来电");
        #(130_000_000.0) see(1'b0, 1'b1, "过了 131 ms");
        fork : f
            begin wait (rst_n === 1'b1); disable f; end
            #(300_000_000.0) disable f;
        join
        $display("  复位线低了 %.0f ms，手册说 140 – 280", ($realtime - t0) / 1.0e6);
        if ($realtime - t0 < 140.0e6 || $realtime - t0 > 280.0e6) bad++;
        #(1_000_000.0) see(1'b1, 1'b0, "松手以后");
        board.SW1.pressed = 1'b1;
        #(1_000_000.0) see(1'b0, 1'b1, "按着按键");
        board.SW1.pressed = 1'b0;
        #(1_000_000.0) see(1'b1, 1'b0, "放开按键");
        if (bad == 0) $display("PASS  复位小板");
        else          $display("FAIL  复位小板，%0d 处不对", bad);
        $finish(0);
    end
endmodule
