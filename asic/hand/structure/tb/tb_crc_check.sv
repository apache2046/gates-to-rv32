`timescale 1ns/1ps
// 两种 CRC 检查器用同一个测试台：随机的包，一包接一包，中间不停；有的包故意弄坏一位
module tb_crc_check;
`ifdef PLAIN
    localparam int LATE = 3;                      // 最后一个字送进去以后，第几个周期看得到 ok
`else
    localparam int LATE = 4;                      // 换过基的多一级流水
`endif
    logic clk = 0, rst = 0, ok;
    logic [31:0] data = '0;
    crc_check dut (.clk, .rst, .data, .ok);
    always #5 clk = ~clk;

    // 参照：一位一位地算，低位先走
    function automatic logic [31:0] serial(input logic [31:0] c, input logic [31:0] d);
        serial = c ^ d;
        for (int i = 0; i < 32; i++) serial = serial[0] ? (serial >> 1) ^ 32'hedb88320 : serial >> 1;
    endfunction

    logic [LATE:0] last = '0, good = '0;          // 排队等着核对的结论
    int packets = 0, broken = 0, errors = 0;

    always @(negedge clk) begin
        if (last[LATE-1]) begin
            packets++;
            if (!good[LATE-1]) broken++;
            if (ok !== good[LATE-1]) begin
                errors++;
                if (errors < 4) $display("第 %0d 包：应当说 %0d，电路说 %0d", packets, good[LATE-1], ok);
            end
        end
    end

    logic [31:0] c;
    int n;
    logic bad;
    initial begin
        for (int p = 0; p < 3000; p++) begin
            n   = $urandom_range(1, 12);                              // 数据有几个字，后面再加一个字的 CRC
            bad = $urandom_range(0, 3) == 0;
            c   = 32'hffffffff;
            for (int k = 0; k <= n; k++) begin
                @(negedge clk);
                #1;
                rst  = (k == 0);
                data = (k < n) ? $urandom : ~c;
                c    = serial(c, data);
                if (bad && k == n / 2) data = data ^ (32'h1 << $urandom_range(0, 31));
                last = {last[LATE-1:0], k == n};
                good = {good[LATE-1:0], !bad};
            end
        end
        for (int k = 0; k <= LATE; k++) begin
            @(negedge clk);
            #1 last = last << 1;
            good = good << 1;
        end
        if (errors == 0 && packets == 3000 && broken > 500) $display("PASS  crc_check：%0d 包，其中 %0d 包是坏的，全都认对了", packets, broken);
        else begin
            $display("FAIL  crc_check：%0d 包里认错 %0d 包", packets, errors);
            $fatal(1);
        end
        $finish(0);
    end
endmodule
