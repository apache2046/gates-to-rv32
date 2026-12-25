// 计数器的测试台，RTL 和门级网表共用：核对 160 个周期的序列，顺便数一数输出一共翻了多少位。
`timescale 1ns/1ps
`ifndef CODE
`define CODE 0
`endif
module tb_count_code;
    localparam int W = (`CODE == 2) ? 16 : 4;
    logic         clk = 1'b0, rst = 1'b1;
    logic [W-1:0] q, last, want;
    int           bad = 0, flips = 0;
    string        vcd;

`ifdef NET
    count_code dut (.*);
`else
    count_code #(.CODE(`CODE)) dut (.*);
`endif
    always #10 clk = ~clk;

    function automatic logic [W-1:0] code(input int n);
        case (`CODE)
            0:       return W'(n);
            1:       return W'(4'(n) ^ (4'(n) >> 1));
            default: return W'(1) << n;
        endcase
    endfunction

    initial begin
        repeat (2) @(posedge clk);
        #1 rst = 1'b0;
        last = q;
        if ($value$plusargs("vcd=%s", vcd)) begin $dumpfile(vcd); $dumpvars(1, dut); end
        for (int n = 1; n <= 160; n++) begin
            @(posedge clk);
            #1 want = code(n % 16);
            if (q !== want) begin bad++; if (bad < 4) $display("第 %0d 个周期：q = %b，应当是 %b", n, q, want); end
            flips += $countones(q ^ last);
            last = q;
        end
        if (bad == 0) $display("PASS  count_code：CODE = %0d，160 个周期里输出一共翻了 %0d 位", `CODE, flips);
        else          $display("FAIL  count_code：错了 %0d 个周期", bad);
        $finish(0);
    end
endmodule
