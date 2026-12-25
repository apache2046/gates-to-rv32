// stairs 的测试台：不写标准答案，只检查需求里的两句话
`timescale 1ns/1ps
module tb_stairs;
    logic s1, s2, s3, lamp, was;
    int   bad = 0;

    stairs dut (.s1(s1), .s2(s2), .s3(s3), .lamp(lamp));

    initial begin
        {s1, s2, s3} = 3'b000;
        #10;
        if (lamp !== 1'b0) begin
            $display("  三个开关都是 0：灯应当是灭的，现在是 %b", lamp);
            bad++;
        end
        // 从 8 种状态出发，分别拨动每一个开关
        for (int i = 0; i < 8; i++)
            for (int k = 0; k < 3; k++) begin
                {s1, s2, s3} = i[2:0];
                #10;
                was = lamp;
                if (k == 0) s1 = ~s1;
                if (k == 1) s2 = ~s2;
                if (k == 2) s3 = ~s3;
                #10;
                if (lamp !== ~was) begin
                    if (bad < 4) $display("  从 s1 s2 s3 = %b 出发，拨动 s%0d：灯还是 %b，没有变", i[2:0], k + 1, lamp);
                    bad++;
                end
            end
        if (bad != 0) begin
            $display("FAIL  stairs：有 %0d 处不合要求", bad);
            $fatal(1);
        end
        $display("PASS  stairs：从任何状态拨动任何一个开关，灯都会变");
        $finish;
    end
endmodule
