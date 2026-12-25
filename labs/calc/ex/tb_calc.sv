`timescale 1ns/1ps
// 验收测试台：256 × 256 × 4 种输入全部试一遍，按需求表分类记账。
// 它只看数码管上显示的是什么，不管里面怎样做。标准答案用软件的办法得到：
// 先算出整数，再用 $sformat 变成十进制文字，右对齐，前面补空格
module tb_calc;
    logic [7:0]      a, b;
    logic [1:0]      op;
    logic [3:0][6:0] seg;

    calc dut (.a(a), .b(b), .op(op), .seg(seg));

    int          tried [1:7], wrong [1:7];
    logic [31:0] shown, want;                   // 四个字符
    logic [31:0] first_shown [1:7], first_want [1:7];
    int          first_a [1:7], first_b [1:7];

    // 一位数码管的图案代表哪个字符；认不出来的写成 ?
    function automatic logic [7:0] glyph(input logic [6:0] s);
        case (s)
            7'b000_0000: glyph = " ";
            7'b011_1111: glyph = "0";
            7'b000_0110: glyph = "1";
            7'b101_1011: glyph = "2";
            7'b100_1111: glyph = "3";
            7'b110_0110: glyph = "4";
            7'b110_1101: glyph = "5";
            7'b111_1101: glyph = "6";
            7'b000_0111: glyph = "7";
            7'b111_1111: glyph = "8";
            7'b110_1111: glyph = "9";
            7'b100_0000: glyph = "-";
            7'b111_1001: glyph = "E";
            7'b101_0000: glyph = "r";
            default:     glyph = "?";
        endcase
    endfunction

    task automatic check(input int x, input int z, input int k);
        int v, req;
        case (k)
            0:       begin v = x + z; req = 1; end
            1:       begin v = x - z; req = (v < 0) ? 3 : 2; end
            2:       begin v = x * z; req = (v > 9999) ? 5 : 4; end
            default: begin v = (z == 0) ? 0 : x / z; req = (z == 0) ? 7 : 6; end
        endcase
        case (req)
            5:       want = "----";
            7:       want = " Err";
            default: $sformat(want, "%4d", v);
        endcase
        a = x[7:0]; b = z[7:0]; op = k[1:0];
        #1;
        shown = {glyph(seg[3]), glyph(seg[2]), glyph(seg[1]), glyph(seg[0])};
        tried[req]++;
        if (shown !== want) begin
            if (wrong[req] == 0) begin
                first_a[req] = x; first_b[req] = z;
                first_shown[req] = shown; first_want[req] = want;
            end
            wrong[req]++;
        end
    endtask

    task automatic report(input int r, input string name, input string sym);
        $write("  R%0d  %s %6d 组  ", r, name, tried[r]);
        if (wrong[r] == 0) $display("通过");
        else $display("错 %0d 组。%0d %s %0d 应当显示 [%s]，现在是 [%s]",
                      wrong[r], first_a[r], sym, first_b[r], first_want[r], first_shown[r]);
    endtask

    int bad = 0, reqs = 0;
    initial begin
        for (int r = 1; r <= 7; r++) begin tried[r] = 0; wrong[r] = 0; end
        for (int k = 0; k < 4; k++)
            for (int i = 0; i < 256; i++)
                for (int j = 0; j < 256; j++) check(i, j, k);
        report(1, "加法                    ", "+");
        report(2, "减法，够减              ", "-");
        report(3, "减法，不够减，要有负号  ", "-");
        report(4, "乘法，不超过 9999       ", "×");
        report(5, "乘法，超过 9999         ", "×");
        report(6, "除法，取商              ", "÷");
        report(7, "除以 0                  ", "÷");
        for (int r = 1; r <= 7; r++) begin
            bad += wrong[r];
            if (wrong[r] == 0) reqs++;
        end
        if (bad != 0) begin
            $display("FAIL  calc：通过了 %0d 条需求，共 7 条；262144 组里错了 %0d 组", reqs, bad);
            $fatal(1);
        end
        $display("PASS  calc：7 条需求全部通过，262144 组输入全部正确");
        $finish;
    end
endmodule
