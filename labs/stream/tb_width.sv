// 8 位 → 32 位 → 8 位：两头用通用测试台，中间再盯着拼出来的 32 位字，先来的字节必须在低位
`timescale 1ns/1ps
module tb_width;
    logic        clk, rst, in_valid, in_ready, out_valid, out_ready, w_valid, w_ready;
    logic [7:0]  in_data, out_data;
    logic [31:0] w_data;
    logic [7:0]  n;                               // 下一个字的第一个字节应当是几

    widen  #(.WIDTH(8), .N(4)) dut_w (.clk, .rst, .in_valid, .in_ready, .in_data,
                                      .out_valid(w_valid), .out_ready(w_ready), .out_data(w_data));
    narrow #(.WIDTH(8), .N(4)) dut_n (.clk, .rst, .in_valid(w_valid), .in_ready(w_ready), .in_data(w_data),
                                      .out_valid, .out_ready, .out_data);
    hs_bench #(.NAME("widen + narrow"), .LAT(5), .RATE(100), .CAP(8), .GROUP(4)) bench (.*);

    always @(posedge clk) begin
        if (rst) n <= 8'd0;
        else if (w_valid && w_ready) begin
            if (w_data !== {n + 8'd3, n + 8'd2, n + 8'd1, n}) $fatal(1, "拼出来的字是 %h，应当是 %h", w_data, {n + 8'd3, n + 8'd2, n + 8'd1, n});
            n <= n + 8'd4;
        end
    end

    initial begin
        $dumpfile("build/width.vcd");
        $dumpvars(0, tb_width);
        #100000 $dumpoff;                 // 后面都是随机测试，波形不记了
    end
endmodule
