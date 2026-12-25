// 写错的版本。先看验收报告，再来这里找
module uartcalc #(
    parameter int CLKS_PER_BIT = 104        // 时钟频率 ÷ 波特率：12 MHz ÷ 115200
) (
    input  logic clk,
    input  logic rst,
    input  logic rx,
    output logic tx
);
    if (CLKS_PER_BIT < 8) begin : g_check
        $error("uartcalc: CLKS_PER_BIT must be 8 or more");
    end

    logic       rx_valid, rx_ready, frame_err, overrun, broken;
    logic [7:0] rx_data;
    logic       ch_valid, ch_ready, ch_bad;
    logic [7:0] ch_data;
    logic       job_valid, job_ready, res_valid, res_ready;
    logic       txt_valid, txt_ready, tx_valid, tx_ready;
    logic [7:0] txt_data, tx_data;

    logic       busy, take_ready;

    calc_pkg::job_t    job;
    calc_pkg::result_t result;

    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_rx (
        .clk, .rst, .rx,
        .valid(rx_valid), .ready(rx_ready), .data(rx_data), .frame_err, .overrun
    );

    // 坏掉的字节没有数据可以排队，就在下一个字符上做个记号：它们一定属于同一道题
    always_ff @(posedge clk) begin
        if (rst)                       broken <= 1'b0;
        else if (frame_err || overrun) broken <= 1'b1;
        else if (rx_valid && rx_ready) broken <= 1'b0;
    end

    fifo #(.WIDTH(9), .DEPTH(4)) u_in (
        .clk, .rst,
        .in_valid(rx_valid),  .in_ready(rx_ready),  .in_data({broken, rx_data}),
        .out_valid(ch_valid), .out_ready(ch_ready), .out_data({ch_bad, ch_data})
    );

    always_ff @(posedge clk) begin                   // 从交出一道题，到回答的换行送出去
        if (rst)                                              busy <= 1'b0;
        else if (job_valid && job_ready)                      busy <= 1'b1;
        else if (tx_valid && tx_ready && tx_data == 8'h0a)    busy <= 1'b0;
    end
    assign ch_ready = take_ready && !busy;

    parse u_parse (
        .clk, .rst,
        .in_valid(ch_valid && !busy), .in_ready(take_ready),
        .in_char(ch_data),     .in_bad(ch_bad),
        .out_valid(job_valid), .out_ready(job_ready), .out_job(job)
    );

    compute u_compute (
        .clk, .rst,
        .in_valid(job_valid),  .in_ready(job_ready),  .in_job(job),
        .out_valid(res_valid), .out_ready(res_ready), .out_result(result)
    );

    print u_print (
        .clk, .rst,
        .in_valid(res_valid),  .in_ready(res_ready),  .in_result(result),
        .out_valid(txt_valid), .out_ready(txt_ready), .out_char(txt_data)
    );

    fifo #(.WIDTH(8), .DEPTH(16)) u_out (
        .clk, .rst,
        .in_valid(txt_valid), .in_ready(txt_ready), .in_data(txt_data),
        .out_valid(tx_valid), .out_ready(tx_ready), .out_data(tx_data)
    );

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk, .rst,
        .valid(tx_valid), .ready(tx_ready), .data(tx_data), .tx
    );
endmodule
