// 通用测试台：凡是“一头进、一头出、先进先出”的握手模块，都接到它上面来测。
//   1. 空着的时候送一个数进去，几个周期之后出来（延迟）
//   2. 两头都全速，平均每个周期过几个（吞吐，单位是百分之一个）
//   3. 出口堵死，里面能装下几个（容量）
//   4. 两头各按不同的概率随机停顿，再让下游先等 valid：一个不丢、一个不重、次序不变，出口上守规矩
// 延迟、吞吐、容量和预期的不一样也算失败：性能是接口约定的一部分。
`timescale 1ns/1ps
module hs_bench #(
    parameter     NAME  = "dut",
    parameter int WIDTH = 8,
    parameter int LAT   = 1,
    parameter int RATE  = 100,
    parameter int CAP   = 1,
    parameter int GROUP = 1              // 凑够几个才出得来：位宽转换是 4，其余都是 1
) (
    output logic             clk,
    output logic             rst,
    output logic             in_valid,
    input  logic             in_ready,
    output logic [WIDTH-1:0] in_data,
    input  logic             out_valid,
    output logic             out_ready,
    input  logic [WIDTH-1:0] out_data
);
    int   src_pct, sink_pct, limit, sent, got, bad_order, bad_rule;
    logic shy;
    int   cycle, t_in, t_first, t_last;
    int   lat, rate, cap, total;

    rand_src  #(.WIDTH(WIDTH)) src (.clk, .rst, .pct(src_pct), .limit, .valid(in_valid), .ready(in_ready), .data(in_data), .sent);
    rand_sink #(.WIDTH(WIDTH)) snk (.clk, .rst, .pct(sink_pct), .shy, .valid(out_valid), .ready(out_ready), .data(out_data), .got, .errors(bad_order));
    hs_watch  #(.NAME("出口"), .WIDTH(WIDTH)) eye (.clk, .rst, .valid(out_valid), .ready(out_ready), .data(out_data), .errors(bad_rule));

    initial clk = 1'b0;
    always #5 clk = ~clk;

    // 记下第一个数进来的周期、第一个和最后一个数出去的周期
    always @(posedge clk) begin
        if (rst) begin
            cycle <= 0;
            t_in  <= -1;
        end else begin
            cycle <= cycle + 1;
            if (in_valid && in_ready && t_in < 0) t_in <= cycle;
            if (out_valid && out_ready) begin
                if (got == 0) t_first <= cycle;
                t_last <= cycle;
            end
        end
    end

    // 复位，然后按给定的概率跑，直到收齐 n 个
    task automatic run(input int n, input int sp, input int kp, input logic sh);
        @(negedge clk) rst = 1'b1;
        src_pct = sp; sink_pct = kp; shy = sh; limit = n;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 2000 + n * 40 && got < n && bad_order == 0 && bad_rule == 0; i++) @(negedge clk);
        repeat (20) @(negedge clk);                    // 多看几个周期：有没有多出来的
        judge(n);
    endtask

    task automatic judge(input int n);
        if (bad_order != 0) $fatal(1, "%s：收到的数不对", NAME);
        if (bad_rule != 0)  $fatal(1, "%s：出口上违反了握手的规矩", NAME);
        if (got != n)       $fatal(1, "%s：送进去 %0d 个，只出来 %0d 个", NAME, sent, got);
        total += n;
    endtask

    initial begin
        rst = 1'b1; src_pct = 0; sink_pct = 0; shy = 1'b0; limit = 0; total = 0;
        run(GROUP, 100, 100, 1'b0);
        lat = t_first - t_in;
        if (lat != LAT) $fatal(1, "%s：延迟 %0d 个周期，应当是 %0d", NAME, lat, LAT);
        run(1000, 100, 100, 1'b0);
        rate = (999 * 100 + (t_last - t_first) / 2) / (t_last - t_first);
        if (rate != RATE) $fatal(1, "%s：全速时每 100 个周期过 %0d 个，应当是 %0d", NAME, rate, RATE);

        // 出口堵死 100 个周期，数一数收了几个；再放开，全部流出来
        @(negedge clk) rst = 1'b1;
        src_pct = 100; sink_pct = 0; limit = 200;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (100) @(negedge clk);
        cap = sent;
        sink_pct = 100;
        repeat (500) @(negedge clk);
        judge(200);
        if (cap != CAP) $fatal(1, "%s：装得下 %0d 个，应当是 %0d", NAME, cap, CAP);

        run(3000, 100,  50, 1'b0);
        run(3000,  50, 100, 1'b0);
        run(3000,  50,  50, 1'b0);
        run(1000, 100,  10, 1'b0);
        run(1000,  10, 100, 1'b0);
        run(3000,  70,  70, 1'b1);

        $display("PASS  %s：延迟 %0d，吞吐 %0d %%，容量 %0d；%0d 个数，不丢、不重、不乱", NAME, lat, rate, cap, total);
        $finish;
    end
endmodule
