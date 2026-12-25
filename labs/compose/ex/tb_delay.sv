// 练习 delay 的测试台：N = 0、1、2、5、12 同时测，另有一份 W = 1
`timescale 1ns/1ps
module tb_delay;
    localparam int KINDS = 6;
    localparam int DEEP  = 16;
    function automatic int pick(input int i);
        case (i)
            0: pick = 0;
            1: pick = 1;
            2: pick = 2;
            3: pick = 5;
            4: pick = 12;
            default: pick = 3;                          // 这一份 W = 1
        endcase
    endfunction

    logic              clk = 1'b0, rst = 1'b1, in_valid = 1'b0;
    logic [7:0]        in_data = '0;
    logic [KINDS-1:0]  out_valid;
    logic [7:0]        out_data [KINDS];
    logic              was_valid [DEEP];                // was_valid[n]：n 个周期之前的输入
    logic [7:0]        was_data  [DEEP];
    int                bad = 0, seen = 0;

    for (genvar k = 0; k < KINDS - 1; k++) begin : g_n
        delay #(.W(8), .N(pick(k))) dut (.clk, .rst, .in_valid, .in_data, .out_valid(out_valid[k]), .out_data(out_data[k]));
    end
    delay #(.W(1), .N(3)) narrow (.clk, .rst, .in_valid, .in_data(in_data[0]), .out_valid(out_valid[KINDS-1]), .out_data(out_data[KINDS-1][0]));
    assign out_data[KINDS-1][7:1] = '0;

    always #5 clk = ~clk;

    initial begin
        for (int i = 0; i < DEEP; i++) begin
            was_valid[i] = 1'b0; was_data[i] = '0;
        end
        repeat (3) @(negedge clk);
        rst = 1'b0;
        repeat (3000) begin
            @(negedge clk);
            in_valid = ($urandom_range(0, 3) != 0);
            in_data  = 8'($urandom);
            was_valid[0] = in_valid;
            was_data[0]  = in_data;
            #1;
            for (int k = 0; k < KINDS; k++) begin
                logic [7:0] want;
                want = (k == KINDS - 1) ? {7'd0, was_data[pick(k)][0]} : was_data[pick(k)];
                if (out_valid[k] !== was_valid[pick(k)] || (out_valid[k] && out_data[k] !== want)) begin
                    if (bad < 4) $display("  N = %0d：应当看到 %0d 个周期之前的 valid=%b data=%h，现在是 valid=%b data=%h",
                                          pick(k), pick(k), was_valid[pick(k)], want, out_valid[k], out_data[k]);
                    bad++;
                end
                if (out_valid[k]) seen++;
            end
            if (bad >= 4) $fatal(1, "FAIL  delay：见上面");
            @(posedge clk);
            for (int i = DEEP - 1; i > 0; i--) begin
                was_valid[i] = was_valid[i-1];
                was_data[i]  = was_data[i-1];
            end
        end
        $display("PASS  delay：N = 0、1、2、3、5、12 都对，核对了 %0d 个数", seen);
        $finish;
    end
endmodule
