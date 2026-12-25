// 反面教材：参考模型和设计用了同一个思路，也带着同一个误会。
// model_ptr 也用读写指针，判断满的那一句是同一个人写的：“写指针绕过来了，读指针还没有绕”。
//   make twin DUT=bugs/fifo_lap.sv      错的设计：两边错得一样，PASS
//   make twin                           对的设计：反而 FAIL
`timescale 1ns/1ps
module model_ptr #(
    parameter int DEPTH = 16,
    localparam int AW   = $clog2(DEPTH)
) (
    input  logic       clk, rst, in_valid, out_ready,
    input  logic [7:0] in_data,
    output logic       in_ready, out_valid,
    output logic [7:0] out_data
);
    logic [7:0]  store [DEPTH];
    logic [AW:0] w, r;

    assign in_ready  = !(w[AW-1:0] == r[AW-1:0] && w[AW] && !r[AW]);     // 同一个误会
    assign out_valid = (w != r);
    assign out_data  = store[r[AW-1:0]];

    always @(posedge clk) begin
        if (rst) begin
            w <= '0;
            r <= '0;
        end else begin
            if (in_valid && in_ready) begin
                store[w[AW-1:0]] <= in_data;
                w <= w + 1'b1;
            end
            if (out_valid && out_ready) r <= r + 1'b1;
        end
    end
endmodule

module tb_twin;
    localparam int DEPTH = 16;

    logic       clk = 1'b0, rst = 1'b1, in_valid = 1'b0, out_ready = 1'b0;
    logic [7:0] in_data = '0;
    logic       in_ready, out_valid, m_in_ready, m_out_valid;
    logic [7:0] out_data, m_out_data;

    fifo #(.WIDTH(8), .DEPTH(DEPTH)) dut (.*);
    model_ptr #(.DEPTH(DEPTH)) model (
        .clk, .rst, .in_valid, .out_ready, .in_data,
        .in_ready(m_in_ready), .out_valid(m_out_valid), .out_data(m_out_data));

    always #5 clk = ~clk;

    int unsigned rng = 32'h9E37_79B9;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    int p_push = 50, p_pop = 50, full = 0;
    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 2000; i++) begin
            if (i % 50 == 0) begin
                p_push = 10 + 40 * int'(rnd() % 3);
                p_pop  = 10 + 40 * int'(rnd() % 3);
            end
            in_valid  = (rnd() % 100 < p_push);
            in_data   = 8'(rnd());
            out_ready = (rnd() % 100 < p_pop);
            #1;
            if (in_ready !== m_in_ready || out_valid !== m_out_valid ||
                (out_valid && out_data !== m_out_data)) begin
                $display("FAIL  twin：%0d ns，设计和模型不一样：in_ready %b / %b",
                         $time, in_ready, m_in_ready);
                $fatal(1);
            end
            if (in_valid && !in_ready) full++;
            @(negedge clk);
        end
        $display("PASS  twin：2000 个周期，设计和模型处处一致，其中有 %0d 个周期满了还想写", full);
        $finish(0);
    end
endmodule
