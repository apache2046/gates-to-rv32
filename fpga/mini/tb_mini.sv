// 把位流装进小 FPGA，再和 RTL 一起跑：同样的输入，每个周期的 8 个输出脚都要一样。
//   +bits=build/cnt4.bits +circuit=0      0 = cnt4，1 = seq101，2 = add3
//   +flip=17                              装之前把位流的第 17 位翻过来
//   +sweep                                把每个真值表位各翻一次，数一数有几位翻了会被看出来
`timescale 1ns/1ps
module tb_mini;
    localparam int BITS = 632;

    logic       clk = 1'b0, rst = 1'b1, cfg_en = 1'b0, cfg_in = 1'b0;
    logic [7:0] in = 8'd1, chip, rtl [3];
    logic       bits [BITS];
    int         circuit = 0, flip = -1, wrong, seen, used;
    string      file = "build/cnt4.bits";

    mini_fpga dut (.clk, .rst, .cfg_en, .cfg_in, .pin_in(in), .pin_out(chip));
    cnt4   u0 (.clk, .in, .out(rtl[0]));
    seq101 u1 (.clk, .in, .out(rtl[1]));
    add3   u2 (.clk, .in, .out(rtl[2]));

    always #5 clk = ~clk;

    // 装一次位流：每个下降沿换一位，上升沿移进去
    task automatic load(input int flipped);
        @(negedge clk) rst = 1'b1;
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < BITS; i++) begin
            cfg_en = 1'b1;
            cfg_in = bits[i] ^ (i == flipped);
            @(negedge clk);
        end
        cfg_en = 1'b0;
    endtask

    // 跑 n 个周期，返回有几个周期不一样。开头两个周期按住复位
    task automatic compare(input int n, input bit talk, output int bad);
        bad = 0;
        for (int i = 0; i < n; i++) begin
            in = 8'($urandom);
            in[0] = (i < 2) || (circuit != 2 ? $urandom_range(40) == 0 : in[0]);     // 复位要少来；加法器没有复位
            @(posedge clk);
            #1;
            if (chip !== rtl[circuit]) begin
                bad++;
                if (talk && bad == 1) $display("第 %0d 个周期第一次不一样：in=%b，芯片 %b，RTL %b", i, in, chip, rtl[circuit]);
            end
            @(negedge clk);
        end
    endtask

    initial begin
        $dumpfile("build/mini.vcd");
        void'($value$plusargs("bits=%s", file));
        void'($value$plusargs("circuit=%d", circuit));
        void'($value$plusargs("flip=%d", flip));
        $readmemb(file, bits);
        if ($test$plusargs("sweep")) begin
            seen = 0;
            for (int c = 0; c < 16; c++) begin
                used = 0;
                for (int k = 0; k < 16; k++) begin
                    load(c * 37 + k);
                    compare(300, 1'b0, wrong);
                    if (wrong != 0) used++;
                end
                seen += used;
                if (used != 0) $display("单元 %2d：16 格里有 %2d 格翻了会出错", c, used);
            end
            $display("PASS  sweep：256 个真值表位里，%0d 位翻了会出错，%0d 位翻了没有人看得出来", seen, 256 - seen);
        end else begin
            $dumpvars(1, tb_mini);
            load(flip);
            compare(2000, 1'b1, wrong);
            if (wrong != 0) $display("FAIL  mini：2000 个周期里有 %0d 个和 RTL 不一样", wrong);
            else            $display("PASS  mini：装配置用了 %0d 个周期，之后 2000 个周期和 RTL 处处相同", BITS);
        end
        $finish;
    end
endmodule
