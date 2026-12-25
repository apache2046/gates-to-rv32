// 练习 shift4 的测试台：4 种方式 × 32 种移位量，每种试 40 个数。标准答案一位一位地挪出来
`timescale 1ns/1ps
module tb_shift4;
    logic [31:0] d, y, want;
    logic [4:0]  shamt;
    logic [1:0]  mode;
    int          bad [4] = '{0, 0, 0, 0};
    int          total = 0;

    shift4 dut (.d(d), .shamt(shamt), .mode(mode), .y(y));

    task automatic check(input logic [31:0] v);
        d = v;
        want = v;
        repeat (shamt)
            case (mode)
                2'b00:   want = {want[30:0], 1'b0};
                2'b01:   want = {1'b0, want[31:1]};
                2'b10:   want = {want[31], want[31:1]};
                default: want = {want[0], want[31:1]};
            endcase
        #1;
        total++;
        if (y !== want) begin
            if (bad[mode] < 2)
                $display("  mode=%b d=%h shamt=%0d：y=%h，应当是 %h", mode, d, shamt, y, want);
            bad[mode]++;
        end
    endtask

    initial begin
        for (int i = 0; i < 128; i++) begin
            {mode, shamt} = i[6:0];
            check(32'h8000_0001);
            check(32'h7FFF_FFFE);
            repeat (38) check($urandom);
        end
        if (bad[0] + bad[1] + bad[2] + bad[3] != 0) begin
            $display("FAIL  shift4：四种方式各错 %0d、%0d、%0d、%0d 组", bad[0], bad[1], bad[2], bad[3]);
            $fatal(1);
        end
        $display("PASS  shift4：%0d 组全部正确", total);
        $finish;
    end
endmodule
