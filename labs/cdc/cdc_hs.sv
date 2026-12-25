// 握手过桥：把 clk_a 域的一个字送到 clk_b 域，两边都是 valid / ready。
// 只有两根控制线（req、ack）过同步器；数据线不过同步器，等它稳了再采。
// 两个时钟谁快谁慢都行，代价是慢：每送一个字，请求和确认各要过一次同步器。
module cdc_hs #(
    parameter int W = 8
) (
    input  logic         clk_a,
    input  logic         rst_a,
    input  logic         a_valid,
    output logic         a_ready,
    input  logic [W-1:0] a_data,

    input  logic         clk_b,
    input  logic         rst_b,
    output logic         b_valid,
    input  logic         b_ready,
    output logic [W-1:0] b_data
);
    logic [W-1:0] hold;                     // clk_a 域：正在送的那个字。对面确认之前一直不变
    logic         req_a, ack_a;             // clk_a 域：req 翻一次 = 送出一个字；ack_a 是对面的确认
    logic         req_b, ack_b;             // clk_b 域：req_b 是对面的请求；ack 翻一次 = 取走了

    // ── clk_a 域 ──
    assign a_ready = (req_a == ack_a);      // 上一个字已经确认，才接下一个

    always_ff @(posedge clk_a) begin
        if (rst_a) begin
            req_a <= 1'b0;
        end else if (a_valid && a_ready) begin
            hold  <= a_data;
            req_a <= ~req_a;
        end
    end

    sync2 u_ack (.clk(clk_a), .d(ack_b), .q(ack_a));

    // ── clk_b 域 ──
    sync2 u_req (.clk(clk_b), .d(req_a), .q(req_b));

    always_ff @(posedge clk_b) begin
        if (rst_b) begin
            ack_b   <= 1'b0;
            b_valid <= 1'b0;
        end else begin
            // 看到请求的时候，hold 已经稳定了至少一个周期：现在采它是安全的
            if (req_b != ack_b && !b_valid) begin
                b_data  <= hold;
                b_valid <= 1'b1;
            end
            if (b_valid && b_ready) begin
                b_valid <= 1'b0;
                ack_b   <= ~ack_b;          // 下游取走了：告诉对面可以送下一个
            end
        end
    end
endmodule
