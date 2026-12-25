`timescale 1ns/1ps
// 两种乘法器接同一串输入，每个周期换一组。mul1 的结果隔 2 个沿出来，mul2 隔 3 个；标准答案用 64 位整数算。
module tb_mul2;
    logic        clk = 1'b0;
    logic [31:0] a = 32'd6, b = 32'd7, y1, y2;
    logic [1:0]  op = 2'b00;
    always #5 clk = ~clk;

    mul1 one (.clk, .a, .b, .op, .y(y1));
    mul2 two (.clk, .a, .b, .op, .y(y2));

    logic [31:0] want [4];                                  // 最近四组的标准答案，want[0] 是最新的
    int          n = 0, bad = 0;

    function automatic logic [31:0] model(input logic [1:0] k, input logic [31:0] x, input logic [31:0] y);
        logic signed [63:0] sx, sy, p;
        sx = {(k == 2'b11) ? 32'd0 : {32{x[31]}}, x};
        sy = {k[1]         ? 32'd0 : {32{y[31]}}, y};
        p  = sx * sy;
        model = (k == 2'b00) ? p[31:0] : p[63:32];
    endfunction

    function automatic logic [31:0] pick();
        case ($urandom % 4)
            0:       pick = 32'h8000_0000;
            1:       pick = 32'hFFFF_FFFF;
            2:       pick = $urandom >> ($urandom % 32);
            default: pick = $urandom;
        endcase
    endfunction

    initial begin
        $dumpfile("build/mul2.vcd");
        $dumpvars(0, tb_mul2);
        for (n = 0; n < 5000; n++) begin
            for (int k = 3; k > 0; k--) want[k] = want[k-1];
            want[0] = model(op, a, b);
            @(negedge clk);
            if (n == 20) $dumpoff;
            if (n >= 1 && y1 !== want[1]) begin
                bad++;
                if (bad == 1) $display("  mul1：第 %0d 组得到 %h，应当是 %h", n - 1, y1, want[1]);
            end
            if (n >= 2 && y2 !== want[2]) begin
                bad++;
                if (bad == 1) $display("  mul2：第 %0d 组得到 %h，应当是 %h", n - 2, y2, want[2]);
            end
            if (n < 4) begin                                // 开头几组选小的数，波形上看得清
                a = 32'd10 * (n + 1);
                b = 32'd3 + n;
            end else begin
                a  = pick();
                b  = pick();
                op = 2'($urandom);
            end
        end
        if (bad != 0) begin
            $display("FAIL  mul2：%0d 处不对", bad);
            $fatal(1);
        end
        $display("PASS  mul2：%0d 组，两种乘法器都对，每个周期进一组", n);
        $finish;
    end
endmodule
