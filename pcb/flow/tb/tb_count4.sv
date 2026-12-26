// 整块板的测试台：和人用这块板时一样，只碰插座和按键，只看灯。板子是 KiCad 的网表变来的。
`timescale 1ns / 1ps

module tb_count4;
    supply1 v33;
    supply0 gnd;
    count4 board (.J1_1(v33), .J1_2(gnd));

    wire [3:0] lamps = {board.D4.lit, board.D3.lit, board.D2.lit, board.D1.lit};
    int        bad   = 0;

    task press();                                       // 按一下 COUNT
        board.SW1.pressed = 1'b1; #1000;
        board.SW1.pressed = 1'b0; #1000;
    endtask

    initial begin
        #1000;
        board.SW2.pressed = 1'b1; #500;                 // 按住 CLEAR 再按 COUNT：同步清零要有一个时钟沿
        press();
        board.SW2.pressed = 1'b0; #500;
        for (int i = 0; i <= 20; i++) begin
            if (lamps !== i[3:0]) begin
                if (bad < 4) $display("按了 %0d 下：灯是 %b，应当是 %b", i, lamps, i[3:0]);
                bad++;
            end
            press();
        end
        if (bad > 0) $fatal(1, "FAIL  count4：21 次里有 %0d 次不对", bad);
        $display("PASS  count4：按 20 下，灯每次都对");
        $finish(0);
    end
endmodule
