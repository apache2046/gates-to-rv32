`timescale 1ns/1ps
// 标准答案用实数算：两个数各除以 256，相乘，再换回最近的一格，超出范围就夹住
module tb_qmul;
    logic signed [15:0] a, b, y;
    int                 bad_round = 0, bad_sat = 0, total = 0;

    qmul dut (.a(a), .b(b), .y(y));

    localparam logic [15:0] CORNERS [8] = '{16'h0000, 16'h0001, 16'hFFFF, 16'h7FFF,
                                            16'h8000, 16'h0100, 16'hFF00, 16'h0080};

    task automatic check(input logic [15:0] x, input logic [15:0] z);
        real exact, near;
        int  want;
        a = x; b = z;
        #1;
        exact = $itor($signed(x)) * $itor($signed(z)) / 256.0;      // 单位：一格
        near  = $floor(exact + 0.5);
        want  = near > 32767.0 ? 32767 : near < -32768.0 ? -32768 : $rtoi(near);
        total++;
        if (y !== want[15:0]) begin
            if (bad_round + bad_sat < 4)
                $display("  %h × %h（%9.4f × %9.4f）：y=%h（%9.4f），应当是 %h（%9.4f）",
                         a, b, $itor(a) / 256.0, $itor(b) / 256.0,
                         y, $itor(y) / 256.0, want[15:0], $itor(want) / 256.0);
            if (near > 32767.0 || near < -32768.0) bad_sat++;
            else                                   bad_round++;
        end
    endtask

    initial begin
        for (int i = 0; i < 8; i++) for (int j = 0; j < 8; j++) check(CORNERS[i], CORNERS[j]);
        for (int i = 0; i < 20000; i++)
            check(16'($urandom), 16'($signed($urandom) >>> (16 + $urandom % 12)));
        if (bad_round + bad_sat != 0) begin
            $display("FAIL  qmul：%0d 组里，舍入错 %0d 组，饱和错 %0d 组", total, bad_round, bad_sat);
            $fatal(1);
        end
        $display("PASS  qmul：%0d 组全部正确", total);
        $finish;
    end
endmodule
