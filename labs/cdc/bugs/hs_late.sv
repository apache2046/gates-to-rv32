// 和 cdc_hs.sv 只差一处：先把数据写进 hold，下一个 clk_a 周期才翻 req_a（“让数据多稳一个周期”）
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
    logic [W-1:0] hold;
    logic         req_a, ack_a, go_a;
    logic         req_b, ack_b;

    assign a_ready = (req_a == ack_a) && !go_a;

    always_ff @(posedge clk_a) begin
        if (rst_a) begin
            req_a <= 1'b0;
            go_a  <= 1'b0;
        end else begin
            go_a <= a_valid && a_ready;
            if (a_valid && a_ready) hold  <= a_data;
            if (go_a)               req_a <= ~req_a;
        end
    end

    sync2 u_ack (.clk(clk_a), .d(ack_b), .q(ack_a));
    sync2 u_req (.clk(clk_b), .d(req_a), .q(req_b));

    always_ff @(posedge clk_b) begin
        if (rst_b) begin
            ack_b   <= 1'b0;
            b_valid <= 1'b0;
        end else begin
            if (req_b != ack_b && !b_valid) begin
                b_data  <= hold;
                b_valid <= 1'b1;
            end
            if (b_valid && b_ready) begin
                b_valid <= 1'b0;
                ack_b   <= ~ack_b;
            end
        end
    end
endmodule
